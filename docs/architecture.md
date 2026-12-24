# Architecture

The agent answers plain-English questions about Formula 1. It is a fixed LangGraph pipeline: the order of steps is set in code, and the LLM is called only where judgment is needed.

The knowledge sources (the data dictionary and the schema graph) are read once, at the start. Their content is saved in the agent's state, and every later step works from the state. Only the execute step has a database connection, and it is read-only.

```mermaid
flowchart TD
    Q([question]) --> START([START])
    START --> P

    P{"pick_tables (LLM)<br/>route + tables + answer"}
    MD[(data_dictionary.md)] -.->|whole file| P

    P -->|general or out_of_scope:<br/>answer filled in| END1([END])
    P -->|data| C

    C["get_context<br/>joins for the picked tables"]
    G[(Neo4j schema graph)] -.->|join paths| C
    MD -.->|whole file| C

    C --> W["write_sql (LLM)"]
    W --> K["check_sql<br/>SELECT only, known tables and columns"]
    K -->|fail, retry once| W
    K -->|pass| E["execute<br/>read-only DuckDB, 1,000-row cap, timeout"]
    E -->|error, retry once| W
    E --> S["summarize (LLM)<br/>formatted answer"]
    S --> END2([END])
```

| Step | Type | What it does | Reads | Writes to state |
|---|---|---|---|---|
| pick_tables | LLM | Decides the route. For data questions, picks the tables. For general and out-of-scope questions, writes the answer directly. | question, `data_dictionary.md` | route, tables, answer |
| get_context | function | Gets join paths between the picked tables, and combines them with the dictionary into one context text | tables, Neo4j, `data_dictionary.md` | context |
| write_sql | LLM | Writes one SELECT query. On a retry, it also sees the failed query and its error. | question, context, sql, error | sql, attempts |
| check_sql | function | Rejects anything but a single SELECT, and unknown tables or columns | sql, DuckDB schema (names only) | error |
| execute | function | Runs the query with a row cap and timeout | sql, DuckDB | columns, rows, truncated, error |
| summarize | LLM | Writes the final answer from the rows; all rows are also returned for a CSV | question, sql, columns, rows | answer |

The dictionary and the graph are read only in the first two steps. After `get_context`, no step reads either source again.

A failed check or a query error goes back to `write_sql` with the error message, once. After that the agent stops and reports the error.
