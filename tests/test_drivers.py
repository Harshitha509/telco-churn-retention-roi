"""Tests for the churn rate calculations."""

import pandas as pd

from src.drivers import ADD_ONS, churn_by, churn_by_add_on


def test_churn_by_counts_and_rates():
    customers = pd.DataFrame(
        {"contract": ["A", "A", "A", "A", "B"], "churned": [True, False, False, False, True]}
    )
    assert churn_by(customers, "contract") == [
        {"group": "A", "customers": 4, "churned": 1, "churn_rate": 0.25},
        {"group": "B", "customers": 1, "churned": 1, "churn_rate": 1.0},
    ]


def test_churn_by_add_on_splits_with_and_without():
    customers = pd.DataFrame({column: [True, True, False, False] for column in ADD_ONS})
    customers["churned"] = [True, False, True, True]

    first = churn_by_add_on(customers)[0]

    assert (first["customers_with"], first["customers_without"]) == (2, 2)
    assert (first["churn_rate_with"], first["churn_rate_without"]) == (0.5, 1.0)
