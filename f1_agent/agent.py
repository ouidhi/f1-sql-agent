# imports
import os
import sys
import threading
from typing import Literal, NotRequired

import duckdb
import sqlglot
from dotenv import load_dotenv
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy
from pydantic import BaseModel, Field
from sqlglot import exp
from typing_extensions import TypedDict

from f1_agent.config import (
    FALLBACK_MODEL,
    FORBIDDEN,
    GOOGLE_MODEL,
    LLM_ATTEMPTS,
    LLM_TIMEOUT_S,
    MAX_ROWS,
    PREVIEW_ROWS,
    TIMEOUT_S,
)
from f1_agent.schema_graph import join_path

# helper functions
from f1_agent.utils import (
    after_check,
    after_execute,
    after_pick,
    connect_db,
    read_dictionary,
    route_pick_prompt,
    rows_as_text,
    table_names,
    write_sql_prompt,
)

# lad model
load_dotenv()

limiter = InMemoryRateLimiter(requests_per_second=0.05, max_bucket_size=1)

groq = ChatGroq(
    model=FALLBACK_MODEL,
    temperature=0,
    max_retries=LLM_ATTEMPTS,
    timeout=LLM_TIMEOUT_S,
    rate_limiter=limiter if os.getenv("EVAL_MODE") else None,
)

gemini = ChatGoogleGenerativeAI(
    model=GOOGLE_MODEL,
    temperature=0,
    max_retries=LLM_ATTEMPTS,
    timeout=LLM_TIMEOUT_S,
    rate_limiter=limiter if os.getenv("EVAL_MODE") else None,
)

llm = gemini.with_fallbacks([groq])


# data schemas
# whole agent state - maintained throuhout a conversation
class AgentState(TypedDict):
    question: str

    # from route_pick
    route: NotRequired[Literal["general", "data", "out_of_scope"]]
    tables: NotRequired[list[str]]

    # from get_context
    context: NotRequired[str]

    # from write_sql
    sql: NotRequired[str]
    attempts: NotRequired[int]

    # from check_sql / execute_sql
    error: NotRequired[str | None]

    # from execute_sql
    columns: NotRequired[list[str]]
    rows: NotRequired[list[tuple]]
    truncated: NotRequired[bool]

    # from summarize_answer / route_pick
    answer: NotRequired[str]


# output of pick_tables llm node - with route and tables
class TablePick(BaseModel):
    route: Literal["general", "data", "out_of_scope"]
    tables: list[str] = Field(default_factory=list)
    answer: str | None = Field(
        default=None,
        description="Only for general or out_of_scope: the reply to the user",
    )


# LLM calling node functions
# pick_tables function
def route_pick(state: AgentState) -> dict:
    """Based on route and question, picks tables needed for this question"""

    prompt = route_pick_prompt(state["question"])

    picker = llm.with_structured_output(TablePick, method="json_schema", strict=True)
    result = picker.invoke(prompt)
    known = table_names()
    tables = [t for t in result.tables if t in known]

    return {"route": result.route, "tables": tables, "answer": result.answer}


# write_sql function
def write_sql(state: AgentState) -> dict:
    """Generate sql query from question and tables picked."""
    retry = ""
    if state.get("error"):
        retry = f"""
Your previous query failed.
Query: {state["sql"]}
Error: {state["error"]}
Fix it."""

    prompt = write_sql_prompt(state["context"], retry, state["question"])

    sql = llm.invoke(prompt).text.strip()
    sql = sql.removeprefix("```sql").removeprefix("```").removesuffix("```").strip()

    return {"sql": sql, "attempts": state.get("attempts", 0) + 1}


# summarize function
def summarize_ans(state: AgentState) -> dict:
    """Gives proper nicely formatted final answer."""
    columns = state["columns"]
    rows = state["rows"]
    if not rows:
        return {
            "answer": "No matching data found for that question in the 1950–2024 dataset."
        }

    table = rows_as_text(columns, rows)
    note = f"(showing {min(len(rows), PREVIEW_ROWS)} of {len(rows)} rows"
    note += ", result was capped at 1,000 rows)" if state.get("truncated") else ")"
    prompt = f"""Answer the question in 1–3 sentences using ONLY the result below.
Do not add facts, numbers or names that are not in the result.
If the result doesn't fully answer the question, say what it does show.

Question: {state["question"]}
SQL used: {state["sql"]}
Result {note}:
{table}
"""
    answer = llm.invoke(prompt).text.strip()

    return {"answer": f"{answer}\n\n{table}\n\n{note}"}


# NON LLM functions


# get_context function
def get_context(state: AgentState) -> dict:
    """Using tables needed and question, read grpah db and gets joins"""
    joins = join_path(state["tables"])
    join_lines = (
        "\n".join(
            f"{j['from_table']}.{j['from_col']} = {j['to_table']}.{j['to_col']}"
            for j in joins
        )
        or "(single table, no joins needed)"
    )

    context = f"""{read_dictionary()}

    ## joins to use:
    {join_lines}"""

    return {"context": context}


# check_sql function
def check_sql(state: AgentState) -> dict:
    """Checks if sql written by write_sql is correct and no errors"""
    sql = state["sql"]
    try:
        stmts = sqlglot.parse(sql, read="duckdb")
    except sqlglot.errors.ParseError as e:
        return {"error": f"SQL syntax error: {str(e).splitlines()[0]}"}
    if len(stmts) != 1:
        return {"error": "Write exactly one SQL statement."}
    if not isinstance(stmts[0], exp.Query) or stmts[0].find(*FORBIDDEN):
        return {"error": "Only SELECT queries are allowed."}

    with connect_db() as conn:
        try:
            conn.execute(f"EXPLAIN {sql}")  # checks names without running the query
        except duckdb.Error as e:
            return {"error": str(e).splitlines()[0]}
    return {"error": None}


# execute_sql function
def execute_sql(state: AgentState) -> dict:
    """Connects to duckdb and executes checked sql query and writtens result"""
    with connect_db() as conn:
        timer = threading.Timer(TIMEOUT_S, conn.interrupt)
        timer.start()
        try:
            cur = conn.execute(state["sql"])
            rows = cur.fetchmany(MAX_ROWS + 1)
            columns = [d[0] for d in cur.description]
        except duckdb.Error as e:
            return {"error": str(e).splitlines()[0]}
        finally:
            timer.cancel()
    return {
        "columns": columns,
        "rows": rows[:MAX_ROWS],
        "truncated": len(rows) > MAX_ROWS,
        "error": None,
    }


def fail(state: AgentState) -> dict:
    error = state.get("error") or "no matching tables found"
    return {
        "answer": f"Sorry, I couldn't build a working query for that.\n\nLast error: {error}"
    }


# build graph
# route_pick -> get_context for joins from graphdb -> write sql -> check sql -> execute sql -> summarize answer
builder = StateGraph(AgentState)

builder.add_node("route_pick", route_pick)
builder.add_node(
    "get_context",
    get_context,
    retry_policy=RetryPolicy(max_attempts=3, initial_interval=1.0, backoff_factor=2.0),
)
builder.add_node("write_sql", write_sql)
builder.add_node("check_sql", check_sql)
builder.add_node("execute_sql", execute_sql)
builder.add_node("summarize_ans", summarize_ans)
builder.add_node("fail", fail)

builder.add_edge(START, "route_pick")
builder.add_conditional_edges("route_pick", after_pick, ["get_context", "fail", END])
builder.add_edge("get_context", "write_sql")
builder.add_edge("write_sql", "check_sql")
builder.add_conditional_edges(
    "check_sql", after_check, ["execute_sql", "write_sql", "fail"]
)
builder.add_conditional_edges(
    "execute_sql", after_execute, ["write_sql", "fail", "summarize_ans"]
)
builder.add_edge("summarize_ans", END)
builder.add_edge("fail", END)

agent = builder.compile()


# ---------- public entry point ----------
def ask(question: str, **metadata) -> dict:
    """Run one question through the agent; returns the final state."""
    return agent.invoke(
        {"question": question}, config={"run_name": "f1-agent", "metadata": metadata}
    )


if __name__ == "__main__":
    question = (
        " ".join(sys.argv[1:]) or "Who gained the most places from the grid in 2024?"
    )
    result = ask(question)
    print(result.get("sql", ""), "\n")
    print(result["answer"])
