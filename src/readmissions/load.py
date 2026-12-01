"""Load clean DataFrames into DuckDB and build the SQL models.

Layers:
    stg_*   typed copies of the source files (written from pandas)
    dim_* / fct_*   conformed hospital dimension and the readmissions fact table
    mart_*  aggregates the analysis and dashboard read from

SQL files in `sql/` run in filename order, so dependencies are explicit.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from readmissions.config import SQL_DIR


def connect(db_path: Path | str) -> duckdb.DuckDBPyConnection:
    if str(db_path) != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path))


def load_staging(con: duckdb.DuckDBPyConnection, hrrp: pd.DataFrame, hospitals: pd.DataFrame):
    con.register("hrrp_df", hrrp)
    con.register("hospitals_df", hospitals)
    con.execute("CREATE OR REPLACE TABLE stg_hrrp AS SELECT * FROM hrrp_df")
    con.execute("CREATE OR REPLACE TABLE stg_hospitals AS SELECT * FROM hospitals_df")
    con.unregister("hrrp_df")
    con.unregister("hospitals_df")


def build_models(con: duckdb.DuckDBPyConnection, sql_dir: Path = SQL_DIR) -> list[str]:
    ran = []
    for path in sorted(sql_dir.glob("*.sql")):
        con.execute(path.read_text())
        ran.append(path.name)
    return ran


def table_counts(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    names = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    return {n: con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in sorted(names)}
