import duckdb
from langgraph.graph import END

from f1_agent.config import DB_PATH, DICT_PATH, PREVIEW_ROWS


# read data dictionary
def read_dictionary() -> str:
    return DICT_PATH.read_text()


def connect_db():
    return duckdb.connect(
        DB_PATH, read_only=True, config={"enable_external_access": False}
    )


# read duckdb table names
def table_names() -> set[str]:
    with connect_db() as conn:
        return {row[0] for row in conn.execute("SHOW TABLES").fetchall()}


# turn rows into text for final answer
def rows_as_text(cols, rows, limit=PREVIEW_ROWS):
    """Small markdown table, so the LLM (and the user) can read the result."""
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body = [
        "| " + " | ".join("" if v is None else str(v) for v in row) + " |"
        for row in rows[:limit]
    ]
    return "\n".join([header, sep, *body])


# conditions for routing
def after_pick(state):
    if state["route"] == "data":
        return "get_context" if state["tables"] else "fail"
    return END


def after_check(state) -> str:
    if state["error"] is None:
        return "execute_sql"
    return "write_sql" if state["attempts"] < 2 else "fail"


def after_execute(state):
    if state["error"] is None:
        return "summarize_ans"
    return "write_sql" if state["attempts"] < 2 else "fail"


"""Prompts"""


# system prompt
def sys_prompt():
    return """ 


"""


# route pick prompt
def route_pick_prompt(question):
    return f"""You route questions for an F1 statistics assistant.

{read_dictionary()}

Rules:
- route "data" for any number, ranking, record or stat. When unsure, choose "data".
- route "general" for questions about how F1 works; put the reply in answer,
  using only the About F1 section.
- route "out_of_scope" for anything not about F1; put a short polite refusal in answer.
- For "data", list every table the query needs.

Question: {question}"""


# write sql prompt
def write_sql_prompt(context, retry, question):
    return f"""Write one DuckDB SQL query that answers the question.

{context}

Rules:
- One SELECT statement only. No INSERT, UPDATE, DELETE, CREATE or DROP.
- Use only the tables and columns listed above, and the joins under "Joins to use".
- Follow the notes (e.g. exclude grid = 0, use the last round for standings).
- Return driver and team names, not ids.
- Return only the SQL, with no explanation and no ``` fences.
{retry}
Question: {question}"""
