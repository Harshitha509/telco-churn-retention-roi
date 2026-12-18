"""Design of the retention offer A/B test, and a SIMULATED run of its analysis.

No real experiment has been run. The simulation shows how the analysis and the decision
rule would work. It says nothing about whether the offer works.
"""

import math

import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_effectsize,
    proportions_ztest,
)

from src.targeting import choose_targets, customer_value


# --- sample size and duration ------------------------------------------------


def sample_size_per_arm(baseline: float, mde: float, alpha: float, power: float) -> int:
    """Customers needed in each arm to detect a drop of `mde` from the baseline churn rate."""
    effect = proportion_effectsize(baseline, baseline - mde)
    return math.ceil(NormalIndPower().solve_power(effect, alpha=alpha, power=power))


def detectable_drop(baseline: float, per_arm: int, alpha: float, power: float) -> float:
    """Smallest drop in churn rate that this many customers per arm can detect."""
    effect = NormalIndPower().solve_power(nobs1=per_arm, alpha=alpha, power=power)
    # undo proportion_effectsize: 2 * (asin(sqrt(p1)) - asin(sqrt(p2)))
    return baseline - math.sin(math.asin(math.sqrt(baseline)) - effect / 2) ** 2


def months_to_enroll(needed: int, available_now: int, new_per_month: int) -> int:
    """Monthly enrollment waves: the current segment first, then newly eligible customers."""
    if needed <= available_now:
        return 1
    return 1 + math.ceil((needed - available_now) / new_per_month)


def segment_size(scored: pd.DataFrame, targeted: pd.Series, total_customers: int) -> dict:
    """Estimate the targeted segment in the full customer file by scaling up the test set.

    The file has no dates, so new eligible customers per month is a stand-in: targeted
    customers in their first month. It ignores older customers who become risky later.
    """
    to_file = total_customers / len(scored)
    first_month = targeted & (scored["tenure_months"] == 1)
    return {
        "available_now_scaled": round(int(targeted.sum()) * to_file),
        "new_per_month_scaled": round(int(first_month.sum()) * to_file),
    }


# --- analysis and decision rule ----------------------------------------------


def analyze_test(control_churned, control_n, offer_churned, offer_n, alpha: float) -> dict:
    """Drop in churn rate (control minus offer) with a confidence interval and p-value."""
    _, p_value = proportions_ztest([control_churned, offer_churned], [control_n, offer_n])
    low, high = confint_proportions_2indep(
        control_churned, control_n, offer_churned, offer_n,
        compare="diff", method="newcomb", alpha=alpha,
    )
    return {
        "control_customers": int(control_n),
        "offer_customers": int(offer_n),
        "control_churn_rate": round(control_churned / control_n, 6),
        "offer_churn_rate": round(offer_churned / offer_n, 6),
        "drop": round(control_churned / control_n - offer_churned / offer_n, 6),
        "drop_ci_low": round(float(low), 6),
        "drop_ci_high": round(float(high), 6),
        "p_value": float(f"{p_value:.3g}"),
    }


def decide(drop: float, p_value: float, break_even_drop: float, alpha: float) -> str:
    """The rule written before the test. Guardrails are checked separately."""
    if drop <= 0 or p_value >= alpha:
        return "don't ship: no reliable drop in churn"
    if drop < break_even_drop:
        return "don't ship: churn fell, but not enough to pay for the offer"
    return "ship, if the guardrails hold"


# --- simulation --------------------------------------------------------------


def simulate_test(segment: pd.DataFrame, per_arm: int, save_rate: float, seed: int) -> dict:
    """SIMULATED churn counts. Draws customers from the targeted test segment.

    Control customers keep their actual outcome. In the offer arm, each customer who
    would have churned is saved with probability `save_rate`, which is assumed.
    """
    rng = np.random.default_rng(seed)
    churned = segment["churned"].to_numpy()
    control = rng.choice(churned, per_arm)
    offer = rng.choice(churned, per_arm) & (rng.random(per_arm) >= save_rate)
    return {"control_churned": int(control.sum()), "offer_churned": int(offer.sum())}


def ship_chances(baseline, drops, per_arm, break_even_drop, alpha, seed, runs=20_000) -> list[dict]:
    """How often the decision rule ships, for different true effects (SIMULATED)."""
    rng = np.random.default_rng(seed)
    rows = []
    for true_drop in drops:
        control = rng.binomial(per_arm, baseline, runs) / per_arm
        offer = rng.binomial(per_arm, baseline - true_drop, runs) / per_arm
        drop, pooled = control - offer, (control + offer) / 2
        z = drop / np.sqrt(2 * pooled * (1 - pooled) / per_arm)
        significant = z > norm.ppf(1 - alpha / 2)
        rows.append(
            {
                "true_drop": round(true_drop, 6),
                "chance_significant": round(float(significant.mean()), 4),
                "chance_ship": round(float((significant & (drop >= break_even_drop)).mean()), 4),
            }
        )
    return rows


# --- everything for results.json ---------------------------------------------


def design_experiment(
    scored: pd.DataFrame, total_customers: int, config: dict, break_even_save_rate: float
) -> dict:
    """Baseline, break-even effect, sample sizes, duration and the SIMULATED analysis."""
    settings, offer = config["experiment"], config["retention_offer"]
    alpha, power, seed = settings["alpha"], settings["power"], settings["simulation_seed"]
    targeted = choose_targets(scored, offer)
    segment = scored[targeted]
    baseline = float(segment["churned"].mean())
    break_even_drop = break_even_save_rate * baseline
    size = segment_size(scored, targeted, total_customers)

    options = []
    for mde in settings["mde_options"]:
        per_arm = sample_size_per_arm(baseline, mde, alpha, power)
        months = months_to_enroll(
            2 * per_arm, size["available_now_scaled"], size["new_per_month_scaled"]
        )
        options.append(
            {
                "mde": mde,
                "is_main": mde == settings["main_mde"],
                "save_rate_equivalent": round(mde / baseline, 6),
                "per_arm": per_arm,
                "total": 2 * per_arm,
                "enrollment_waves": months,
                "days_to_result": (months - 1) * 30 + settings["outcome_window_days"],
            }
        )
    per_arm = next(row["per_arm"] for row in options if row["is_main"])

    counts = simulate_test(segment, per_arm, offer["save_rate"], seed)
    analysis = analyze_test(
        counts["control_churned"], per_arm, counts["offer_churned"], per_arm, alpha
    )
    average_value = float(customer_value(segment["monthly_charges"], offer).mean())
    assumed_drop = offer["save_rate"] * baseline
    return {
        "baseline_churn_rate": round(baseline, 6),
        "break_even_drop": round(break_even_drop, 6),
        "assumed_drop": round(assumed_drop, 6),
        "average_customer_value_projected": round(average_value, 2),
        "segment": size,
        "sample_sizes": options,
        "detectable_drop_if_whole_segment_enrolled": round(
            detectable_drop(baseline, size["available_now_scaled"] // 2, alpha, power), 6
        ),
        "offer_budget_main_test": per_arm * offer["offer_cost"],
        "simulated_test": {
            "label": "SIMULATED. No real experiment has been run.",
            "assumed_save_rate": offer["save_rate"],
            **analysis,
            "offer_cost_per_saved_customer": round(offer["offer_cost"] / analysis["drop"], 2),
            "decision": decide(analysis["drop"], analysis["p_value"], break_even_drop, alpha),
        },
        "simulated_ship_chances": ship_chances(
            baseline, [0.0, 0.05, break_even_drop, settings["main_mde"], assumed_drop],
            per_arm, break_even_drop, alpha, seed,
        ),
    }
