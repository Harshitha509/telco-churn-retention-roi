"""Churn drivers: churn rate by customer group, as numbers and charts.

These are associations in a snapshot, not proof of cause.
"""

from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import PercentFormatter

ADD_ONS = {
    "has_online_security": "Online security",
    "has_tech_support": "Tech support",
    "has_online_backup": "Online backup",
    "has_device_protection": "Device protection",
    "has_streaming_movies": "Streaming movies",
    "has_streaming_tv": "Streaming TV",
}

BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


# --- numbers -----------------------------------------------------------------
# Rates keep six decimals so that rounding to 0.1% for display is only done once.


def load_features(warehouse_path: Path) -> pd.DataFrame:
    """Read the feature mart, one row per customer."""
    with duckdb.connect(str(warehouse_path), read_only=True) as con:
        return con.execute("select * from mart_churn_features order by customer_id").df()


def churn_by(customers: pd.DataFrame, column: str) -> list[dict]:
    """Customers, churned customers and churn rate for each value of a column."""
    grouped = customers.groupby(column)["churned"].agg(["size", "sum", "mean"])
    return [
        {
            "group": str(group),
            "customers": int(row["size"]),
            "churned": int(row["sum"]),
            "churn_rate": round(float(row["mean"]), 6),
        }
        for group, row in grouped.iterrows()
    ]


def churn_by_add_on(internet_customers: pd.DataFrame) -> list[dict]:
    """Churn rate with and without each add-on, among internet customers."""
    rows = []
    for column, label in ADD_ONS.items():
        has_it = internet_customers[column]
        churned = internet_customers["churned"]
        rows.append(
            {
                "add_on": label,
                "customers_with": int(has_it.sum()),
                "customers_without": int((~has_it).sum()),
                "churn_rate_with": round(float(churned[has_it].mean()), 6),
                "churn_rate_without": round(float(churned[~has_it].mean()), 6),
            }
        )
    return rows


def summarize_drivers(customers: pd.DataFrame) -> dict:
    """Every churn driver number used in the README and charts."""
    churned = customers[customers["churned"]]
    monthly = customers[customers["is_month_to_month"]]
    longer = customers[~customers["is_month_to_month"]]
    # Customers without internet cannot buy add-ons, so they are left out of those cuts.
    internet = customers[customers["internet_service"] != "No"]

    return {
        "overall_churn_rate": round(float(customers["churned"].mean()), 6),
        "month_to_month_share_of_customers": round(len(monthly) / len(customers), 6),
        "month_to_month_share_of_churn": round(float(churned["is_month_to_month"].mean()), 6),
        "monthly_charges_total": round(float(customers["monthly_charges"].sum()), 2),
        "monthly_charges_of_churned": round(float(churned["monthly_charges"].sum()), 2),
        "by_contract": churn_by(customers, "contract"),
        "by_tenure": churn_by(customers, "tenure_bucket"),
        "by_payment_method": churn_by(customers, "payment_method"),
        "by_internet_service": churn_by(customers, "internet_service"),
        "by_tenure_month_to_month": churn_by(monthly, "tenure_bucket"),
        "by_tenure_longer_contract": churn_by(longer, "tenure_bucket"),
        "by_payment_method_month_to_month": churn_by(monthly, "payment_method"),
        "by_internet_service_month_to_month": churn_by(monthly, "internet_service"),
        "internet_customers_churn_rate": round(float(internet["churned"].mean()), 6),
        "by_add_on_count_internet_only": churn_by(internet, "add_on_count"),
        "by_add_on_internet_only": churn_by_add_on(internet),
    }


# --- charts ------------------------------------------------------------------


def pct(rate: float) -> str:
    """0.2654 -> '26.5%'."""
    return f"{rate:.1%}"


def rates(rows: list[dict]) -> dict:
    """Look up churn rate by group name."""
    return {row["group"]: row["churn_rate"] for row in rows}


def new_chart(title: str, subtitle: str, row_count: int):
    """Empty horizontal bar chart with the shared style."""
    plt.rcParams["font.family"] = ["Segoe UI", "Arial", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(9, 1.9 + 0.55 * row_count), layout="constrained")
    fig.suptitle(title, x=0.01, ha="left", fontsize=14, fontweight="bold", color=INK)
    ax.set_title(subtitle, loc="left", fontsize=10, color=MUTED, pad=22)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    ax.spines["left"].set_color(BASELINE)
    ax.tick_params(length=0, colors=MUTED, labelsize=10)
    return fig, ax


def add_value_labels(ax, bars) -> None:
    """Print the churn rate at the end of each bar."""
    labels = [pct(bar.get_width()) for bar in bars]
    ax.bar_label(bars, labels=labels, padding=4, color=INK, fontsize=10)


def save_chart(fig, path: Path) -> None:
    """Write the chart to disk and free the memory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def bar_chart(rows, title, subtitle, average, average_label, path) -> None:
    """One bar per group, with a dashed line at the average churn rate."""
    fig, ax = new_chart(title, subtitle, len(rows))
    names = [f"{row['group']}  (n={row['customers']:,})" for row in rows]
    bars = ax.barh(names, [row["churn_rate"] for row in rows], height=0.5, color=BLUE)
    add_value_labels(ax, bars)
    ax.axvline(average, color=MUTED, linewidth=1.5, linestyle=(0, (4, 3)), zorder=3)
    ax.annotate(
        f"{average_label} {pct(average)}",
        xy=(average, 1), xycoords=("data", "axes fraction"),
        xytext=(0, 5), textcoords="offset points",
        ha="center", color=MUTED, fontsize=9,
    )
    ax.invert_yaxis()
    ax.margins(x=0.12)
    save_chart(fig, path)


def paired_bar_chart(names, first, second, series_names, title, subtitle, path) -> None:
    """Two bars per group, for comparing two kinds of customer."""
    fig, ax = new_chart(title, subtitle, len(names) * 1.3)
    positions = range(len(names))
    top = ax.barh([p - 0.19 for p in positions], first, height=0.34, color=BLUE)
    bottom = ax.barh([p + 0.19 for p in positions], second, height=0.34, color=ORANGE)
    add_value_labels(ax, top)
    add_value_labels(ax, bottom)
    ax.set_yticks(list(positions), names)
    ax.legend(
        [top, bottom], series_names, loc="lower left", bbox_to_anchor=(-0.01, 0.985),
        ncols=2, frameon=False, fontsize=10, labelcolor=MUTED,
    )
    ax.invert_yaxis()
    ax.margins(x=0.12)
    save_chart(fig, path)


def save_driver_charts(drivers: dict, figures_dir: Path) -> None:
    """Draw every churn driver chart. Titles are filled in from the numbers."""
    overall = drivers["overall_churn_rate"]
    contract = rates(drivers["by_contract"])
    tenure = rates(drivers["by_tenure"])
    payment = rates(drivers["by_payment_method"])
    internet = rates(drivers["by_internet_service"])
    add_ons = rates(drivers["by_add_on_count_internet_only"])
    everyone = "Churn rate, all customers"

    bar_chart(
        drivers["by_contract"],
        f"{pct(contract['Month-to-month'])} of month-to-month customers churn, "
        f"against {pct(contract['Two year'])} on two-year contracts",
        everyone, overall, "Average", figures_dir / "churn_by_contract.png",
    )
    bar_chart(
        drivers["by_tenure"],
        f"First-year customers churn at {pct(tenure['0-12 months'])}, "
        f"falling to {pct(tenure['49+ months'])} after four years",
        everyone, overall, "Average", figures_dir / "churn_by_tenure.png",
    )
    bar_chart(
        sorted(drivers["by_payment_method"], key=lambda row: -row["churn_rate"]),
        f"Electronic check payers churn at {pct(payment['Electronic check'])}, "
        "more than twice any other method",
        everyone, overall, "Average", figures_dir / "churn_by_payment_method.png",
    )
    service_names = {"No": "No internet"}
    bar_chart(
        [
            {**row, "group": service_names.get(row["group"], row["group"])}
            for row in sorted(drivers["by_internet_service"], key=lambda r: -r["churn_rate"])
        ],
        f"Fiber customers churn at {pct(internet['Fiber optic'])}, "
        f"against {pct(internet['DSL'])} on DSL",
        everyone, overall, "Average", figures_dir / "churn_by_internet_service.png",
    )
    bar_chart(
        [
            {**row, "group": f"{row['group']} add-ons".replace("1 add-ons", "1 add-on")}
            for row in drivers["by_add_on_count_internet_only"]
        ],
        f"Churn falls from {pct(add_ons['0'])} with no add-ons to {pct(add_ons['6'])} with all six",
        "Churn rate, internet customers only",
        drivers["internet_customers_churn_rate"], "Internet average",
        figures_dir / "churn_by_add_on_count.png",
    )
    by_add_on = drivers["by_add_on_internet_only"]
    paired_bar_chart(
        [row["add_on"] for row in by_add_on],
        [row["churn_rate_with"] for row in by_add_on],
        [row["churn_rate_without"] for row in by_add_on],
        ["Has the add-on", "Does not have it"],
        "Security and support go with much lower churn, streaming barely matters",
        "Churn rate, internet customers only",
        figures_dir / "churn_by_add_on_type.png",
    )
    monthly = drivers["by_tenure_month_to_month"]
    longer = drivers["by_tenure_longer_contract"]
    longer_rates = [row["churn_rate"] for row in longer]
    paired_bar_chart(
        [row["group"] for row in monthly],
        [row["churn_rate"] for row in monthly],
        longer_rates,
        ["Month-to-month", "One or two year contract"],
        "Tenure only matters without a contract: customers on one stay at "
        f"{min(longer_rates):.0%} to {max(longer_rates):.0%} churn",
        everyone, figures_dir / "churn_by_tenure_and_contract.png",
    )
