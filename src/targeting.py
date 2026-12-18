"""Who should get a retention offer, and is it worth the money?

Every dollar figure here is PROJECTED: it depends on the save rate, offer cost, margin
and months of value assumed in config.yaml. Two versions are reported:
- expected: uses the model's churn probabilities, as we would before a campaign
- backtest: uses who actually churned in the test set, with the same assumptions
The backtest checks the model. It does not check the save rate, which needs an experiment.
"""

import numpy as np
import pandas as pd

SCALE = 1000  # "scaled" results are per this many customers


# --- profit formula ----------------------------------------------------------


def customer_value(monthly_charges, offer: dict):
    """Profit from keeping a customer: monthly bill x months of value x gross margin."""
    return monthly_charges * offer["months_of_value"] * offer["gross_margin"]


def offer_profit(churn, monthly_charges, offer: dict):
    """Net profit from making the offer to each customer.

    `churn` is a probability for an expected figure, or 0/1 for a backtest. The offer
    cost is paid for every customer contacted, including those who would have stayed.
    """
    saved_value = churn * offer["save_rate"] * customer_value(monthly_charges, offer)
    return saved_value - offer["offer_cost"]


def break_even_risk(monthly_charges, offer: dict):
    """Churn risk above which the offer pays for itself. Above 1 means it never does."""
    return offer["offer_cost"] / (offer["save_rate"] * customer_value(monthly_charges, offer))


def choose_targets(customers: pd.DataFrame, offer: dict) -> pd.Series:
    """Contact a customer only when the expected profit is above zero.

    This uses predictions only, never actual churn, so the backtest stays fair.
    """
    profit = offer_profit(customers["churn_probability"], customers["monthly_charges"], offer)
    return profit > 0


# --- comparing plans ---------------------------------------------------------


def evaluate_plan(customers: pd.DataFrame, targeted: pd.Series, offer: dict) -> dict:
    """Net profit of contacting the targeted customers, for the test set and scaled."""
    group = customers[targeted]
    expected = float(
        offer_profit(group["churn_probability"], group["monthly_charges"], offer).sum()
    )
    backtest = float(
        offer_profit(group["churned"].astype(int), group["monthly_charges"], offer).sum()
    )
    to_scale = SCALE / len(customers)
    return {
        "targeted_customers": len(group),
        "targeted_share": round(len(group) / len(customers), 6),
        "offer_spend_test_set": round(len(group) * offer["offer_cost"], 2),
        "expected_net_test_set": round(expected, 2),
        "backtest_net_test_set": round(backtest, 2),
        "expected_net_scaled_per_1000": round(expected * to_scale, 2),
        "backtest_net_scaled_per_1000": round(backtest * to_scale, 2),
    }


def top_share(scores: pd.Series, count: int) -> pd.Series:
    """Mark the `count` customers with the highest scores."""
    chosen = scores.sort_values(ascending=False, kind="stable").index[:count]
    return scores.index.isin(chosen)


def random_plan(everyone: dict, count: int) -> dict:
    """Average result of contacting `count` customers at random: a share of everyone."""
    share = count / everyone["targeted_customers"]
    plan = {
        key: round(value * share, 2)
        for key, value in everyone.items()
        if key.startswith(("offer_spend", "expected", "backtest"))
    }
    return {"targeted_customers": count, "targeted_share": round(share, 6), **plan}


def backtest_interval(customers, targeted, offer, seed: int, draws: int = 5000) -> dict:
    """95% bootstrap interval for the backtest, scaled per 1,000 customers.

    Covers the luck of which customers are in the test set. It does not cover being
    wrong about the save rate or any other assumption.
    """
    profit = offer_profit(customers["churned"].astype(int), customers["monthly_charges"], offer)
    profit = np.where(targeted, profit, 0.0)
    rng = np.random.default_rng(seed)
    means = [rng.choice(profit, size=len(profit)).mean() for _ in range(draws)]
    low, high = np.percentile(means, [2.5, 97.5]) * SCALE
    return {"low_scaled_per_1000": round(float(low), 2), "high_scaled_per_1000": round(float(high), 2)}


def profit_curve(customers: pd.DataFrame, offer: dict) -> pd.DataFrame:
    """Cumulative net profit per 1,000 customers as more are contacted, best first."""
    ranked = customers.assign(
        expected=offer_profit(customers["churn_probability"], customers["monthly_charges"], offer),
        backtest=offer_profit(customers["churned"].astype(int), customers["monthly_charges"], offer),
    ).sort_values("expected", ascending=False, kind="stable")
    to_scale = SCALE / len(ranked)
    curve = pd.DataFrame(
        {
            "share_targeted": np.arange(1, len(ranked) + 1) / len(ranked),
            "expected": ranked["expected"].cumsum().to_numpy() * to_scale,
            "backtest": ranked["backtest"].cumsum().to_numpy() * to_scale,
        }
    )
    curve["random"] = curve["share_targeted"] * curve["expected"].iloc[-1]
    start = pd.DataFrame([dict.fromkeys(curve.columns, 0.0)])
    return pd.concat([start, curve], ignore_index=True)


# --- sensitivity -------------------------------------------------------------


def sensitivity_row(customers: pd.DataFrame, base_targets: pd.Series, offer: dict) -> dict:
    """Best plan under changed assumptions, and what the original plan would earn."""
    best = evaluate_plan(customers, choose_targets(customers, offer), offer)
    unchanged = evaluate_plan(customers, base_targets, offer)
    return {
        "targeted_share": best["targeted_share"],
        "expected_net_scaled_per_1000": best["expected_net_scaled_per_1000"],
        "backtest_net_scaled_per_1000": best["backtest_net_scaled_per_1000"],
        "original_plan_expected_net_scaled_per_1000": unchanged["expected_net_scaled_per_1000"],
        "original_plan_backtest_net_scaled_per_1000": unchanged["backtest_net_scaled_per_1000"],
    }


def sensitivity_table(customers: pd.DataFrame, offer: dict, ranges: dict) -> list[dict]:
    """Change one assumption at a time and keep the others at their base value."""
    base_targets = choose_targets(customers, offer)
    options = {
        "save_rate": ranges["save_rates"],
        "offer_cost": ranges["offer_costs"],
        "gross_margin": ranges["gross_margins"],
        "months_of_value": ranges["months_of_value"],
    }
    return [
        {"assumption": name, "value": value, "is_base": value == offer[name],
         **sensitivity_row(customers, base_targets, {**offer, name: value})}
        for name, values in options.items()
        for value in values
    ]


def break_even_save_rate(customers: pd.DataFrame, targeted: pd.Series, offer: dict) -> dict:
    """Save rate at which the chosen plan earns exactly nothing."""
    group = customers[targeted]
    value = customer_value(group["monthly_charges"], offer)
    cost = len(group) * offer["offer_cost"]
    return {
        "expected": round(cost / float((group["churn_probability"] * value).sum()), 6),
        "backtest": round(cost / float((group["churned"] * value).sum()), 6),
    }


# --- everything for results.json ---------------------------------------------


def analyze_targeting(customers: pd.DataFrame, offer: dict, ranges: dict, seed: int) -> dict:
    """Compare ways of choosing customers and test how fragile the answer is."""
    targeted = choose_targets(customers, offer)
    count = int(targeted.sum())
    plan = evaluate_plan(customers, targeted, offer)
    everyone = evaluate_plan(customers, pd.Series(True, index=customers.index), offer)
    risk_only = evaluate_plan(customers, top_share(customers["churn_probability"], count), offer)
    break_even = break_even_save_rate(customers, targeted, offer)
    group = customers[targeted]
    needed = break_even_risk(customers["monthly_charges"], offer)
    return {
        "label": "PROJECTED under the assumptions in config.yaml",
        "assumptions": dict(offer),
        "test_customers": len(customers),
        "plans": {
            "expected_profit_above_zero": plan,
            "same_number_by_risk_only": risk_only,
            "same_number_at_random": random_plan(everyone, count),
            "everyone": everyone,
        },
        "backtest_95_interval": backtest_interval(customers, targeted, offer, seed),
        "net_per_month_of_value": {
            "expected_test_set": round(plan["expected_net_test_set"] / offer["months_of_value"], 2),
            "expected_scaled_per_1000": round(
                plan["expected_net_scaled_per_1000"] / offer["months_of_value"], 2
            ),
        },
        "targeted_group": {
            "average_predicted_risk": round(float(group["churn_probability"].mean()), 6),
            "actual_churn_rate": round(float(group["churned"].mean()), 6),
            "average_monthly_charges": round(float(group["monthly_charges"].mean()), 2),
            "lowest_risk_targeted": round(float(group["churn_probability"].min()), 6),
            "share_of_churners_reached": round(
                float(group["churned"].sum() / customers["churned"].sum()), 6
            ),
        },
        "customers_who_can_never_break_even": round(float((needed >= 1).mean()), 6),
        "break_even_save_rate": break_even,
        # profit is proportional to both, so the same ratio gives break-even months
        "break_even_months_of_value": {
            name: round(offer["months_of_value"] * rate / offer["save_rate"], 2)
            for name, rate in break_even.items()
        },
        "sensitivity": sensitivity_table(customers, offer, ranges),
    }
