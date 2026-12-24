"""Creating graph DB- run once"""

import os

import duckdb
from dotenv import load_dotenv
from neo4j import GraphDatabase

from f1_agent.config import DB_PATH

load_dotenv()

# (from_table, from_column, to_table, to_column)
FOREIGN_KEYS = [
    ("constructor_results", "raceId", "races", "raceId"),
    ("constructor_results", "constructorId", "constructors", "constructorId"),
    ("constructor_standings", "raceId", "races", "raceId"),
    ("constructor_standings", "constructorId", "constructors", "constructorId"),
    ("driver_standings", "raceId", "races", "raceId"),
    ("driver_standings", "driverId", "drivers", "driverId"),
    ("lap_times", "driverId", "drivers", "driverId"),
    ("lap_times", "raceId", "races", "raceId"),
    ("pit_stops", "driverId", "drivers", "driverId"),
    ("pit_stops", "raceId", "races", "raceId"),
    ("qualifying", "raceId", "races", "raceId"),
    ("qualifying", "driverId", "drivers", "driverId"),
    ("qualifying", "constructorId", "constructors", "constructorId"),
    ("races", "circuitId", "circuits", "circuitId"),
    ("races", "year", "seasons", "year"),
    ("results", "raceId", "races", "raceId"),
    ("results", "driverId", "drivers", "driverId"),
    ("results", "constructorId", "constructors", "constructorId"),
    ("results", "statusId", "status", "statusId"),
    ("sprint_results", "raceId", "races", "raceId"),
    ("sprint_results", "driverId", "drivers", "driverId"),
    ("sprint_results", "constructorId", "constructors", "constructorId"),
    ("sprint_results", "statusId", "status", "statusId"),
]


def get_cols(db_path=DB_PATH):
    with duckdb.connect(db_path, read_only=True) as conn:
        rows = conn.execute("""
            SELECT table_name, column_name, data_type
            FROM information_schema.columns
            ORDER BY table_name, ordinal_position
        """).fetchall()

    return [{"table": t, "column": c, "type": ty} for t, c, ty in rows]


def build_graph():
    cols = get_cols()
    fks = [
        dict(zip(["from_table", "from_col", "to_table", "to_col"], fk))
        for fk in FOREIGN_KEYS
    ]

    with GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"]),
    ) as driver:
        db = os.environ.get("NEO4J_DATABASE", "neo4j")

        driver.verify_connectivity()

        driver.execute_query("MATCH (n) DETACH DELETE n")

        driver.execute_query(
            "CREATE CONSTRAINT table_name IF NOT EXISTS "
            "FOR (t:Table) REQUIRE t.name IS UNIQUE"
        )

        driver.execute_query(
            """
            UNWIND $rows AS r
            MERGE (t:Table {name: r.table})
            MERGE (c:Column {id: r.table + '.' + r.column})
              SET c.name = r.column, c.type = r.type
            MERGE (t)-[:HAS_COLUMN]->(c)
        """,
            rows=cols,
            database_=db,
        )

        driver.execute_query(
            """
            UNWIND $fks AS f
            MATCH (a:Table {name: f.from_table}), (b:Table {name: f.to_table})
            MERGE (a)-[:JOINS_TO {from_col: f.from_col, to_col: f.to_col}]->(b)
        """,
            fks=fks,
        )

    print(
        f"Graph built: {len({c['table'] for c in cols})} tables, "
        f"{len(cols)} columns, {len(fks)} joins"
    )


def join_path(tables: list[str]) -> list[dict]:
    """Join conditions connecting all tables, via shortest paths from the first."""
    if len(tables) < 2:
        return []
    query = """
        UNWIND $targets AS target
        MATCH p = shortestPath(
            (a:Table {name: $start})-[:JOINS_TO*..4]-(b:Table {name: target}))
        UNWIND relationships(p) AS r
        RETURN DISTINCT startNode(r).name AS from_table, r.from_col AS from_col,
                        endNode(r).name   AS to_table,   r.to_col   AS to_col
    """
    with GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"]),
    ) as driver:
        records, _, _ = driver.execute_query(
            query,
            start=tables[0],
            targets=tables[1:],
            database_=os.environ.get("NEO4J_DATABASE", "neo4j"),
        )
    return [r.data() for r in records]


if __name__ == "__main__":
    build_graph()
