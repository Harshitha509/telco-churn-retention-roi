"""Streamlit dashboard: who churns, who to target, and how to test the offer.

Reads only from app/data. The profit and sample size formulas come from src/, so the
dashboard and the pipeline always agree.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so that src/ can be imported on Streamlit Cloud

import dashboard_charts as charts  # noqa: E402
from src.experiment import months_to_enroll, sample_size_per_arm  # noqa: E402
from src.targeting import (  # noqa: E402
    break_even_save_rate, choose_targets, evaluate_plan, profit_curve,
)

DATA = ROOT / "app" / "data"


# --- helpers -----------------------------------------------------------------


@st.cache_data
def load_data() -> tuple[dict, pd.DataFrame]:
    """Results and assumptions, plus the scored test customers."""
    data = json.loads((DATA / "dashboard.json").read_text(encoding="utf-8"))
    return data, pd.read_parquet(DATA / "scored_test_customers.parquet")


def dollars(value: float) -> str:
    """-5000 -> '-$5,000'."""
    return f"{'-' if round(value) < 0 else ''}${abs(value):,.0f}"


def text(value: str) -> str:
    """Escape dollar signs, which Streamlit would otherwise read as math."""
    return value.replace("$", r"\$")


def show_chart(title: str, fig, key: str, note: str = "") -> None:
    """A chart with its takeaway as the title."""
    st.markdown(f"#### {text(title)}")
    if note:
        st.caption(text(note))
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def rates(rows: list[dict]) -> dict:
    """Churn rate by group name."""
    return {row["group"]: row["churn_rate"] for row in rows}


# --- tabs --------------------------------------------------------------------


def overview_tab(results: dict) -> None:
    drivers, targeting = results["drivers"], results["targeting"]
    plan = targeting["plans"]["expected_profit_above_zero"]
    everyone = targeting["plans"]["everyone"]
    lost, total = drivers["monthly_charges_of_churned"], drivers["monthly_charges_total"]

    st.markdown(text(
        f"**The short answer:** contact the {plan['targeted_share']:.0%} of customers where the "
        "offer is expected to pay for itself, and test it before rolling it out. That plan is "
        f"projected to earn {dollars(plan['expected_net_scaled_per_1000'])} per 1,000 customers. "
        f"Contacting everyone would lose {dollars(-everyone['expected_net_scaled_per_1000'])}."
    ))
    columns = st.columns(4)
    columns[0].metric("Customers", f"{results['data']['customers']:,}")
    columns[1].metric("Churn rate", f"{drivers['overall_churn_rate']:.1%}")
    columns[2].metric("Monthly billing lost", dollars(lost), help="Monthly bills of churned customers")
    columns[3].metric("Share of billing lost", f"{lost / total:.1%}")

    contract = rates(drivers["by_contract"])
    show_chart(
        f"{contract['Month-to-month']:.1%} of month-to-month customers churn, "
        f"against {contract['Two year']:.1%} on two-year contracts",
        charts.rate_bars(drivers["by_contract"], drivers["overall_churn_rate"], "Average"),
        "overview_contract",
    )
    st.caption(
        "Customer and billing figures are measured from the full dataset. Profit figures are "
        "projected from assumptions you can change in the Targeting ROI tab, and scaled up from "
        f"{targeting['test_customers']:,} test customers."
    )


def drivers_tab(drivers: dict) -> None:
    average = drivers["overall_churn_rate"]
    monthly, longer = drivers["by_tenure_month_to_month"], drivers["by_tenure_longer_contract"]
    longer_rates = [row["churn_rate"] for row in longer]
    show_chart(
        f"First-year month-to-month customers churn at {monthly[0]['churn_rate']:.1%}. "
        f"On a contract, churn stays between {min(longer_rates):.1%} and {max(longer_rates):.1%}",
        charts.paired_bars(
            [row["group"] for row in monthly], [row["churn_rate"] for row in monthly],
            longer_rates, ["Month-to-month", "One or two year contract"],
        ),
        "tenure_contract",
    )

    tenure, payment = rates(drivers["by_tenure"]), rates(drivers["by_payment_method"])
    internet = rates(drivers["by_internet_service"])
    add_ons = rates(drivers["by_add_on_count_internet_only"])
    internet_rows = [
        {**row, "group": "No internet" if row["group"] == "No" else row["group"]}
        for row in drivers["by_internet_service"]
    ]
    cuts = {
        "Tenure": (
            f"Churn falls from {tenure['0-12 months']:.1%} in the first year to "
            f"{tenure['49+ months']:.1%} after four years",
            drivers["by_tenure"], average, "Average",
        ),
        "Payment method": (
            f"Electronic check payers churn at {payment['Electronic check']:.1%}, "
            "more than twice any other method",
            drivers["by_payment_method"], average, "Average",
        ),
        "Internet type": (
            f"Fiber customers churn at {internet['Fiber optic']:.1%}, "
            f"against {internet['DSL']:.1%} on DSL",
            internet_rows, average, "Average",
        ),
        "Number of add-ons": (
            f"Internet customers with no add-ons churn at {add_ons['0']:.1%}, "
            f"with all six {add_ons['6']:.1%}",
            drivers["by_add_on_count_internet_only"],
            drivers["internet_customers_churn_rate"], "Internet average",
        ),
    }
    choice = st.radio("Compare customers by", list(cuts), horizontal=True)
    title, rows, reference, reference_name = cuts[choice]
    show_chart(title, charts.rate_bars(rows, reference, reference_name), "driver_choice")

    by_add_on = drivers["by_add_on_internet_only"]
    security = next(row for row in by_add_on if row["add_on"] == "Online security")
    show_chart(
        f"Internet customers with online security churn at {security['churn_rate_with']:.1%}, "
        f"without it {security['churn_rate_without']:.1%}",
        charts.paired_bars(
            [row["add_on"] for row in by_add_on], [row["churn_rate_with"] for row in by_add_on],
            [row["churn_rate_without"] for row in by_add_on],
            ["Has the add-on", "Does not have it"],
        ),
        "add_on_type",
    )
    st.info(
        "These are patterns, not causes. Customers who already plan to stay may be the ones who "
        "sign contracts and buy add-ons."
    )


def model_tab(model: dict) -> None:
    test, top = model["test"], model["test"]["top"]
    st.markdown(
        f"Measured on {model['test_customers']:,} customers the model never saw. Their churn "
        f"rate is {model['test_churn_rate']:.1%}."
    )
    show_chart(
        f"The riskiest 10% of customers churn {top[0]['lift']:.1f} times as often as average",
        charts.lift_bars(top), "lift",
    )
    table = pd.DataFrame(
        {
            "Customers contacted": [f"Riskiest {r['fraction']:.0%} ({r['customers']})" for r in top],
            "Churners among them": [f"{r['precision']:.1%}" for r in top],
            "95% interval": [
                f"{r['precision_ci_low']:.1%} to {r['precision_ci_high']:.1%}" for r in top
            ],
            "Share of all churners reached": [f"{r['recall']:.1%}" for r in top],
        }
    )
    st.dataframe(table, hide_index=True, width="stretch")

    show_chart(
        f"Predicted risk is off by {test['calibration_gap'] * 100:.1f} points on average",
        charts.calibration_dots(model["test_calibration_by_decile"]), "calibration",
        "Ten equal groups of test customers. This matters because the profit formula multiplies "
        "the predicted risk by money.",
    )
    scores = model["cross_validation"]
    st.markdown(
        f"**Why logistic regression?** Gradient boosting did not rank customers better in "
        f"cross-validation (PR-AUC {scores['gradient_boosting']['pr_auc']:.3f} against "
        f"{scores['logistic_regression']['pr_auc']:.3f}), so the simpler model was kept. "
        f"On the test set its ROC-AUC is {test['roc_auc']:.3f}."
    )


def targeting_tab(customers: pd.DataFrame, base: dict) -> None:
    st.markdown(
        "Change the assumptions and see who is worth contacting. The dataset has no information "
        "about offers, so **every profit figure here is projected, not measured**."
    )
    left, right = st.columns(2)
    offer = {
        "offer_cost": left.slider(
            text("Offer cost per customer ($)"), 5, 150, base["offer_cost"], 5
        ),
        "save_rate": left.slider(
            "Save rate: would-be churners the offer keeps (%)",
            1, 60, round(base["save_rate"] * 100),
        ) / 100,
        "months_of_value": right.slider(
            "Months of value from a saved customer", 1, 36, base["months_of_value"]
        ),
        "gross_margin": right.slider(
            "Gross margin (%)", 10, 90, round(base["gross_margin"] * 100), 5
        ) / 100,
    }

    targeted = choose_targets(customers, offer)
    plan = evaluate_plan(customers, targeted, offer)
    everyone = evaluate_plan(customers, pd.Series(True, index=customers.index), offer)
    profit, all_profit = (p["expected_net_scaled_per_1000"] for p in (plan, everyone))

    columns = st.columns(4)
    columns[0].metric("Best share to contact", f"{plan['targeted_share']:.1%}")
    columns[1].metric(
        "Net profit, test set", dollars(plan["expected_net_test_set"]),
        help=f"Projected, for the {len(customers):,} test customers",
    )
    columns[2].metric(
        "Net profit per 1,000 (scaled)", dollars(profit),
        help=f"Test set result x 1,000 / {len(customers):,}. Not a separate measurement.",
    )
    if targeted.any():
        needed = break_even_save_rate(customers, targeted, offer)["expected"]
        columns[3].metric(
            "Break-even save rate", f"{needed:.1%}",
            help="Contacting the same customers loses money if the real save rate is lower",
        )
        contact_all = (
            f"contacting everyone to {'earn' if all_profit >= 0 else 'lose'} "
            f"{dollars(abs(all_profit))}"
        )
        title = (
            f"Contacting the best {plan['targeted_share']:.1%} is projected to earn "
            f"{dollars(profit)} per 1,000 customers, {contact_all}"
        )
    else:
        columns[3].metric("Break-even save rate", "None")
        title = "With these assumptions, the offer does not pay off for any customer"
    show_chart(
        title, charts.profit_lines(profit_curve(customers, offer), plan["targeted_share"], profit),
        "profit", f"Scaled per 1,000 customers from {len(customers):,} test customers.",
    )
    if targeted.any():
        st.markdown(text(
            f"**Check against reality:** using who actually churned instead of predicted risk "
            f"gives {dollars(plan['backtest_net_scaled_per_1000'])} per 1,000 customers (scaled). "
            "This tests the churn model, not the save rate."
        ))


def experiment_tab(experiment: dict, settings: dict) -> None:
    baseline, segment = experiment["baseline_churn_rate"], experiment["segment"]
    break_even = experiment["break_even_drop"] * 100
    st.markdown(text(
        "The save rate is a guess, so the offer should be tested first: half of the targeted "
        f"customers get it and half do not. In that group {baseline:.1%} churn today, and the "
        f"offer needs to cut churn by {break_even:.1f} points to pay for itself."
    ))
    st.caption(
        "The baseline and break-even use the original assumptions, not the sliders in the "
        "Targeting ROI tab."
    )
    left, right = st.columns(2)
    points = left.slider(
        "Smallest drop in churn to detect (points)", 3, 20, round(settings["main_mde"] * 100)
    )
    power = right.slider(
        "Power: chance of detecting a real drop of that size (%)",
        60, 95, round(settings["power"] * 100), 5,
    ) / 100

    def total_needed(drop_points: int) -> int:
        return 2 * sample_size_per_arm(baseline, drop_points / 100, settings["alpha"], power)

    total = total_needed(points)
    available = segment["available_now_scaled"]
    waves = months_to_enroll(total, available, segment["new_per_month_scaled"])
    days = (waves - 1) * 30 + settings["outcome_window_days"]

    columns = st.columns(3)
    columns[0].metric("Customers per group", f"{total // 2:,}")
    columns[1].metric("Customers in total", f"{total:,}")
    columns[2].metric("Days to a result", f"about {days:,}")

    fits = (
        "which fits in today's segment" if waves == 1
        else f"which takes {waves} monthly waves to enroll"
    )
    sizes = pd.DataFrame({"points": range(3, 21)})
    sizes["total"] = [total_needed(p) for p in sizes["points"]]
    show_chart(
        f"Detecting a {points}-point drop takes {total:,} customers, {fits}",
        charts.sample_size_line(sizes, points, total, available), "sample_size",
        f"Two-sided test at alpha {settings['alpha']}, {settings['outcome_window_days']}-day churn.",
    )
    if points < break_even:
        st.warning(
            f"A {points}-point drop is below the {break_even:.1f}-point break-even, so finding "
            "one would not make the offer worth shipping."
        )
    st.caption(
        f"Duration assumes about {available:,} customers available now and "
        f"{segment['new_per_month_scaled']:,} more each month. Both are scaled up from the test "
        "set, and the monthly figure is a rough stand-in because the data has no dates."
    )

    simulated = experiment["simulated_test"]
    with st.expander("See a simulated result (no real test has been run)"):
        st.markdown(
            f"With {simulated['control_customers']} customers per group and an assumed "
            f"{simulated['assumed_save_rate']:.0%} save rate, the simulated drop is "
            f"{simulated['drop'] * 100:.1f} points (95% interval "
            f"{simulated['drop_ci_low'] * 100:.1f} to {simulated['drop_ci_high'] * 100:.1f}). "
            f"The rule written in advance says: **{simulated['decision']}**. The positive result "
            "is built into the assumption. It is not evidence that the offer works."
        )


# --- page --------------------------------------------------------------------


def main() -> None:
    st.set_page_config(page_title="Telco Churn Dashboard", page_icon="📉", layout="wide")
    data, customers = load_data()
    results = data["results"]

    st.title("Telco Churn Dashboard")
    st.markdown("Who is likely to leave, who is worth a retention offer, and how to prove it works.")

    tabs = st.tabs(
        ["Overview", "Churn drivers", "Model performance", "Targeting ROI", "Experiment calculator"]
    )
    with tabs[0]:
        overview_tab(results)
    with tabs[1]:
        drivers_tab(results["drivers"])
    with tabs[2]:
        model_tab(results["model"])
    with tabs[3]:
        targeting_tab(customers, data["offer"])
    with tabs[4]:
        experiment_tab(results["experiment"], data["experiment"])

    st.divider()
    st.caption(
        "All amounts are in US dollars. The dataset describes customers in California but does "
        "not name a currency. Data: IBM Telco Customer Churn, a fictional company, "
        f"{results['data']['customers']:,} customers."
    )


main()
