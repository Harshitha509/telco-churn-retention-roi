"""Tests for the profit formula and the targeting rule."""

import pandas as pd
import pytest

from src.targeting import (
    break_even_risk, choose_targets, customer_value, evaluate_plan, offer_profit,
    profit_curve, random_plan, sensitivity_table,
)

OFFER = {"offer_cost": 50, "save_rate": 0.2, "months_of_value": 12, "gross_margin": 0.5}
RANGES = {
    "save_rates": [0.1, 0.2], "offer_costs": [50], "gross_margins": [0.5], "months_of_value": [12],
}


@pytest.fixture
def customers():
    """Four customers at $100 a month, so each is worth $600 and a save adds $120."""
    return pd.DataFrame(
        {
            "churn_probability": [0.9, 0.5, 0.4, 0.1],
            "churned": [True, False, True, False],
            "monthly_charges": [100.0] * 4,
        }
    )


def test_customer_value_is_profit_not_revenue():
    assert customer_value(100, OFFER) == 600


def test_offer_profit_by_hand():
    assert offer_profit(0.5, 100, OFFER) == pytest.approx(0.5 * 0.2 * 600 - 50)


def test_offer_still_costs_money_when_the_customer_would_have_stayed():
    assert offer_profit(0, 100, OFFER) == -50


def test_profit_is_zero_at_the_break_even_risk():
    risk = break_even_risk(100, OFFER)
    assert offer_profit(risk, 100, OFFER) == pytest.approx(0)


def test_targets_only_customers_with_positive_expected_profit(customers):
    # break-even risk is 50 / 120 = 0.417
    assert choose_targets(customers, OFFER).tolist() == [True, True, False, False]


def test_targeting_ignores_actual_churn(customers):
    flipped = customers.assign(churned=~customers["churned"])
    assert choose_targets(flipped, OFFER).equals(choose_targets(customers, OFFER))


def test_evaluate_plan_test_set_and_scaled(customers):
    plan = evaluate_plan(customers, choose_targets(customers, OFFER), OFFER)
    assert plan["expected_net_test_set"] == pytest.approx(1.4 * 120 - 100)
    assert plan["backtest_net_test_set"] == pytest.approx(1 * 120 - 100)
    assert plan["backtest_net_scaled_per_1000"] == pytest.approx(20 * 1000 / 4)


def test_random_plan_is_a_share_of_contacting_everyone(customers):
    everyone = evaluate_plan(customers, pd.Series([True] * 4), OFFER)
    half = random_plan(everyone, 2)
    assert half["backtest_net_test_set"] == pytest.approx(everyone["backtest_net_test_set"] / 2)


def test_profit_curve_peaks_at_the_chosen_share(customers):
    curve = profit_curve(customers, OFFER)
    assert curve.loc[curve["expected"].idxmax(), "share_targeted"] == 0.5
    assert curve["random"].iloc[-1] == pytest.approx(curve["expected"].iloc[-1])


def test_sensitivity_base_row_matches_the_plan(customers):
    plan = evaluate_plan(customers, choose_targets(customers, OFFER), OFFER)
    base = [r for r in sensitivity_table(customers, OFFER, RANGES) if r["is_base"]]
    assert all(
        r["expected_net_scaled_per_1000"] == plan["expected_net_scaled_per_1000"] for r in base
    )
