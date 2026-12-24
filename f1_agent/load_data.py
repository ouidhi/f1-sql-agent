"""csvs to duckDB- run once"""

from pathlib import Path

import duckdb

from f1_agent.config import DATA_DIR, DB_PATH

ROOT = Path(__file__).resolve().parents[1]


def load(db_path=DB_PATH):
    with duckdb.connect(db_path) as conn:
        for csv in sorted(DATA_DIR.glob("*.csv")):
            table = csv.stem
            conn.execute(rf"""
                    CREATE OR REPLACE TABLE {table} AS
                    SELECT * FROM read_csv('{csv}', header = true, 
                    nullstr= '\N')""")
            n = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"{table}: {n:,} rows")

        conn.execute("UPDATE qualifying SET q2 = NULL WHERE trim(q2) = ''")
        conn.execute("UPDATE qualifying SET q3 = NULL WHERE trim(q3) = ''")


if __name__ == "__main__":
    load()
