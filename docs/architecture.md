# Architecture

The agent is a fixed LangGraph pipeline: the order of steps is set in code, and the LLM is called only where judgment is needed.

```mermaid
flowchart TD
    Q([question]) --> P

    P{"route_pick (LLM)<br/>route + tables + answer"}
    MD[(data_dictionary.md)] -.->|whole file| P

    P -->|general or out_of_scope:<br/>answer filled in| END1([END])
    P -->|data| C
    P -->|data, but no tables found| F

    C["get_context<br/>joins for the picked tables"]
    G[(Neo4j schema graph)] -.->|join paths| C
    MD -.->|whole file| C

    C --> W["write_sql (LLM)"]
    W --> K["check_sql<br/>SELECT only, valid names, no file access"]
    K -->|error, retry once| W
    K -->|pass| E["execute_sql<br/>read-only DuckDB, 1,000-row cap, 10s timeout"]
    E -->|error, retry once| W
    E -->|rows| S["summarize_ans (LLM)"]
    K -->|second failure| F["fail<br/>explains the error"]
    E -->|second failure| F
    S --> END2([END])
    F --> END2
```

| Step | Type | What it does | Writes to state |
|---|---|---|---|
| route_pick | LLM | Decides the route. Picks tables for data questions, or answers general and off-topic ones directly. | route, tables, answer |
| get_context | function | Combines the dictionary with the join paths from Neo4j | context |
| write_sql | LLM | Writes one SELECT query. On a retry, it also sees the failed query and its error. | sql, attempts |
| check_sql | function | Rejects anything but a single SELECT, and unknown tables or columns | error |
| execute_sql | function | Runs the query with a row cap and timeout | columns, rows, truncated, error |
| summarize_ans | LLM | Writes a short answer from the first 20 rows and shows them as a table | answer |
| fail | function | Returns a clear message instead of crashing | answer |

## How errors are handled

| Problem | What happens |
|---|---|
| Bad SQL | The error goes back to `write_sql`, once. Then `fail` explains it. |
| Gemini is slow, busy or down | Each call has a 15s timeout and one retry, then Groq gets the same prompt. |
| Neo4j connection drops | `get_context` is tried up to 3 times. |
| Query runs too long | It is stopped after 10 seconds. |

## API and container

`app/main.py` is a thin FastAPI layer that calls `ask()`. The agent does not depend on it, so the command line, tests and evaluation run without a server.

| Request | Response |
|---|---|
| `GET /` | 200, a simple health check |
| `POST /ask` | 200 with `answer`, `route`, `sql` and `error` |
| Question shorter than 3 or longer than 550 characters | 422, before any LLM call |
| The agent crashes, e.g. both models or Neo4j are down | 503. The details go to the server log, not to the user. |

The Docker image holds the code and the DuckDB file. Neo4j and the LLMs are outside services, reached with keys passed in at startup.

## How it is tested

| | pytest | LangSmith evaluation |
|---|---|---|
| Question it answers | Does the code still work? | Are the model's answers right? |
| Models | Fake | Real Gemini and Groq |
| When | Every pull request, in GitHub Actions | By hand, when the model, prompts or dictionary change |

pytest does not cover the switch from Gemini to Groq or the Neo4j joins. Evaluation results are in [evaluation.md](evaluation.md).

## Why it is built this way

- **Why fixed steps, not a free-running agent?** Every data question needs the same steps in the same order. Fixed steps are easier to test and trace, and the number of LLM calls stays predictable.
- **Why Neo4j for the joins?** Join paths are a graph problem, and reading them from the graph stops the model guessing. With 14 tables a plain list would also work; the graph matters more as a schema grows.
- **Why send the whole dictionary?** It is short enough to fit in every prompt, so there is no search step that could miss something. A much larger schema would need one.
- **Why Markdown for the dictionary?** Someone who knows F1 but not Python can improve the agent's answers by editing it.
- **Why DuckDB?** The data is small and read-only, so a single file with no server is enough.
