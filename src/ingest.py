"""Load the raw Telco CSV into DuckDB without changing any values."""

from pathlib import Path

import duckdb


def load_raw_csv(csv_path: Path, warehouse_path: Path) -> int:
    """Copy the CSV into raw.telco_customers and return the row count.

    Every column is loaded as text. If DuckDB guessed the types, the blank
    TotalCharges values could be changed before we get to look at them, so all
    casting happens in the dbt staging model instead.
    """
    if not csv_path.exists():
        raise FileNotFoundError(
            f"{csv_path} not found. See 'How to run' in the README for the download step."
        )
    warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(warehouse_path)) as con:
        con.execute("create schema if not exists raw")
        con.execute(
            "create or replace table raw.telco_customers as "
            "select * from read_csv(?, header = true, all_varchar = true)",
            [str(csv_path)],
        )
        return con.execute("select count(*) from raw.telco_customers").fetchone()[0]
