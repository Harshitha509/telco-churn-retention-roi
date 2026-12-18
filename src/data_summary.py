"""Headline data facts for the README, read from the warehouse."""

from pathlib import Path

import duckdb

SUMMARY_SQL = """
select
    (select count(*) from stg_customers) as customers,
    (select count(*) from stg_customers where churned) as churned_customers,
    (select round(avg(churned::int), 4) from stg_customers) as churn_rate,
    (select count(*) from raw.telco_customers
        where trim(coalesce("TotalCharges", '')) = '') as blank_total_charges,
    (select count(*) from stg_customers where tenure_months = 0) as zero_tenure_customers,
    (select count(*) from stg_customers
        where tenure_months = 0 and churned) as zero_tenure_churned
"""


def summarize_data(warehouse_path: Path) -> dict:
    """Return row counts, churn rate and the blank TotalCharges counts."""
    with duckdb.connect(str(warehouse_path), read_only=True) as con:
        cursor = con.execute(SUMMARY_SQL)
        names = [column[0] for column in cursor.description]
        return dict(zip(names, cursor.fetchone()))
