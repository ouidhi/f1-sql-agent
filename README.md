# F1 SQL Agent

A LangGraph agent that answers plain-English questions about Formula 1 (1950–2024) by writing and running SQL.

> "Who won the most races in 2023?" → picks tables → finds joins → writes SQL → checks it → runs it → answers

## How it works

- **Routing:** one LLM call decides whether a question is general, needs data, or is off-topic, and picks the tables.
- **Graph retrieval:** a Neo4j graph of the schema (tables and foreign keys) supplies the join paths. It holds no F1 data.
- **Data dictionary:** a [Markdown file](f1_agent/data_dictionary.md) anyone can edit explains the tables, F1 terms and data quirks.
- **Guardrails:** SELECT-only check, read-only database, 1,000-row cap, 10-second timeout, one retry with the error message.

See [docs/architecture.md](docs/architecture.md) for the full diagram.

**Stack:** LangGraph, Gemini, DuckDB, Neo4j, sqlglot, LangSmith

## Setup

Needs [uv](https://docs.astral.sh/uv/), a Gemini API key and a Neo4j instance (AuraDB Free works).

1. Install the dependencies: `uv sync`
2. Download the [Kaggle F1 dataset](https://www.kaggle.com/datasets/rohanrao/formula-1-world-championship-1950-2020) and put the CSVs in `data/`.
3. Create a `.env` file:

   ```
   GOOGLE_API_KEY=
   NEO4J_URI=
   NEO4J_USERNAME=
   NEO4J_PASSWORD=
   NEO4J_DATABASE=

   # optional, for tracing
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=
   LANGSMITH_PROJECT=f1-sql-agent
   ```

4. Load the data and build the graph (once):

   ```bash
   uv run python -m f1_agent.load_data
   uv run python -m f1_agent.schema_graph
   ```

   The graph script clears the Neo4j database first, so use an empty one.

## Usage

```bash
uv run python -m f1_agent.agent "Who won the most races in 2023?"
```
