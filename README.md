# F1 SQL Agent

[![CI](https://github.com/ouidhi/f1-sql-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ouidhi/f1-sql-agent/actions/workflows/ci.yml)

A LangGraph agent that answers plain-English questions about Formula 1 (1950–2024) by writing and running SQL.

> "Who won the most races in 2023?" → picks tables → finds joins → writes SQL → checks it → runs it → answers

**Stack:** LangGraph, Gemini, Groq, DuckDB, Neo4j, sqlglot, LangSmith, FastAPI, Docker, pytest, GitHub Actions

## How it works

<img src="docs/agent-graph.png" alt="Agent graph: route_pick, get_context, write_sql, check_sql, execute_sql, summarize_ans, with a fail step" width="320">

- **Routing:** one LLM call decides whether a question is general, needs data, or is off-topic, and picks the tables.
- **Graph retrieval:** a Neo4j graph of the schema (tables and foreign keys) supplies the join paths. It holds no F1 data.
- **Data dictionary:** a [Markdown file](f1_agent/data_dictionary.md) anyone can edit explains the tables, F1 terms and data quirks.
- **Guardrails:** SELECT-only check, read-only database with no file access, 1,000-row cap, 10-second query timeout.
- **Error handling:** bad SQL gets one retry with the error message. If Gemini fails, Groq answers instead.

More detail, and why it is built this way: [docs/architecture.md](docs/architecture.md)

## Evaluation

30 questions, scored automatically in LangSmith:

| Model | Correct answers | Correct route | Median latency (data questions) | Slowest question |
|---|---|---|---|---|
| Gemini 3.1 Flash-Lite (main) | 28/30 | 30/30 | 3.2s | 70.3s |
| gpt-oss-120b on Groq (fallback) | 28/30 | 30/30 | 3.4s | 3.6s |

What each model got wrong, and why Gemini is the main model: [docs/evaluation.md](docs/evaluation.md)


![Gemini and Groq compared in LangSmith](docs/langsmith-comparison.png)

![LangSmith trace of one question](docs/langsmith-trace.png)
When Gemini fails, Groq answers the same question ([view this trace](https://smith.langchain.com/public/1ebcb95e-fbf1-4b90-a291-18f401849e91/r/01a2b928-5a5e-7264-9af2-1c545b983a8d?start_time=2026-12-27T20%3A19%3A19.262448Z))

## Limitations

- A query can be valid SQL and still answer the wrong question. The guardrails cannot catch that, so the command line and the API return the SQL with every data answer.
- Questions about consecutive runs, such as winning streaks, can be wrong.
- The data stops at the end of 2024.
- Each question stands alone. There is no memory for follow-ups.
- The API has no login or rate limit yet, so it is not ready to be public.

## Setup

Needs [uv](https://docs.astral.sh/uv/), a Gemini API key, a Groq API key and an empty Neo4j instance (AuraDB Free works).

1. Install the dependencies: `uv sync`
2. Copy `.env.example` to `.env` and fill in the keys. LangSmith is optional: without a key, set `LANGSMITH_TRACING_V2=false`.
3. Build the schema graph (once). This clears the Neo4j database first:

   ```bash
   uv run python -m f1_agent.schema_graph
   ```

4. Ask a question:

   ```bash
   uv run python -m f1_agent.agent "Who won the most races in 2023?"
   ```

The database (`f1.duckdb`) is included. To rebuild it, put the CSVs from the [Kaggle F1 dataset](https://www.kaggle.com/datasets/rohanrao/formula-1-world-championship-1950-2020) in `data/` and run `uv run python -m f1_agent.load_data`.

## API

```bash
uv run fastapi dev app/main.py
```

Open http://localhost:8000/docs to try it in the browser, or:

```bash
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "Who won the most races in 2023?"}'
```

The response has `answer`, `route`, `sql` and `error`.

## Docker

```bash
docker build -t f1-agent .
docker run --rm -p 8000:8000 --env-file .env f1-agent
```

The keys are passed in when the container starts and are not stored in the image. Build the schema graph (step 3 above) first.

## Tests

```bash
uv run pytest
```

The tests cover the guardrails, the SQL retry, routing and the API. They use a fake model, so they need no API keys. GitHub Actions runs ruff, pytest and a Docker build on every pull request and every push to `main`.

## Data credit

[Formula 1 World Championship (1950–2024)](https://www.kaggle.com/datasets/rohanrao/formula-1-world-championship-1950-2020) by Vopani on Kaggle (CC0), compiled from the Ergast API.
