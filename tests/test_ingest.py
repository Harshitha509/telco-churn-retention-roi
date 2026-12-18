"""Tests for the raw CSV load."""

import duckdb
import pytest

from src.ingest import load_raw_csv


def test_load_keeps_every_row_and_value_as_text(tmp_path):
    csv_path = tmp_path / "raw.csv"
    csv_path.write_text("customerID,tenure,TotalCharges\nA,0, \nB,2,40.10\n")
    warehouse = tmp_path / "warehouse" / "test.duckdb"

    assert load_raw_csv(csv_path, warehouse) == 2
    assert load_raw_csv(csv_path, warehouse) == 2  # a rerun replaces, not appends

    with duckdb.connect(str(warehouse)) as con:
        rows = con.execute("select * from raw.telco_customers order by 1").fetchall()
    assert rows == [("A", "0", " "), ("B", "2", "40.10")]


def test_missing_file_gives_a_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="How to run"):
        load_raw_csv(tmp_path / "nope.csv", tmp_path / "test.duckdb")
