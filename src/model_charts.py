"""Charts for the model step. Titles are filled in from the results."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MultipleLocator, PercentFormatter

from src.charts import (
    BASELINE, BLUE, GRID, INK, MUTED, ORANGE, new_chart, save_chart,
)

FEATURE_NAMES = {
    "tenure_months": "Tenure", "contract": "Contract type", "internet_service": "Internet type",
    "monthly_charges": "Monthly charges", "payment_method": "Payment method",
    "is_senior_citizen": "Senior citizen", "has_partner": "Has partner",
    "has_dependents": "Has dependents", "has_phone_service": "Phone service",
    "has_multiple_lines": "Multiple lines", "has_online_security": "Online security",
    "has_online_backup": "Online backup", "has_device_protection": "Device protection",
    "has_tech_support": "Tech support", "has_streaming_tv": "Streaming TV",
    "has_streaming_movies": "Streaming movies", "has_paperless_billing": "Paperless billing",
}


def new_plot(title: str, x_label: str, y_label: str, height: float = 5.5):
    """Empty line or dot chart with percentage axes and the shared style."""
    plt.rcParams["font.family"] = ["Segoe UI", "Arial", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(9, height), layout="constrained")
    fig.suptitle(title, x=0.01, ha="left", fontsize=14, fontweight="bold", color=INK)
    ax.set_xlabel(x_label, color=MUTED)
    ax.set_ylabel(y_label, color=MUTED)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(BASELINE)
    ax.tick_params(length=0, colors=MUTED)
    return fig, ax


def gains_chart(scored: pd.DataFrame, model: dict, path: Path) -> None:
    """Share of churners reached as more customers are contacted, riskiest first."""
    caught = scored["churned"].cumsum() / scored["churned"].sum()
    contacted = np.arange(1, len(scored) + 1) / len(scored)
    top = {row["fraction"]: row for row in model["test"]["top"]}
    fig, ax = new_plot(
        f"Contacting the riskiest 20% of customers reaches {top[0.2]['recall']:.0%} of churners",
        f"Share of customers contacted, riskiest first (test set, n={len(scored):,})",
        "Share of churners reached",
    )
    ax.plot(contacted, caught, color=BLUE, linewidth=2, label="Ranked by model")
    ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1.5, linestyle=(0, (4, 3)), label="Random order")
    for fraction, row in top.items():
        ax.plot(fraction, row["recall"], "o", color=BLUE, markersize=9, markeredgecolor="white")
        ax.annotate(
            f"Top {fraction:.0%}: {row['recall']:.0%} of churners, {row['lift']:.1f}x random",
            (fraction, row["recall"]), xytext=(12, -5), textcoords="offset points", color=INK,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
        )
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.legend(frameon=False, labelcolor=MUTED, loc="lower right")
    save_chart(fig, path)


def calibration_chart(model: dict, path: Path) -> None:
    """Predicted risk against actual churn for ten equal groups of test customers."""
    rows = model["test_calibration_by_decile"]
    gap = model["test"]["calibration_gap"]
    fig, ax = new_plot(
        f"Predicted risk is off by {gap * 100:.1f} points on average across risk groups",
        "Average predicted churn risk (test set, ten equal groups)", "Actual churn rate",
    )
    ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1.5, linestyle=(0, (4, 3)),
            label="Perfect calibration")
    ax.plot([r["predicted"] for r in rows], [r["actual"] for r in rows], "o",
            color=BLUE, markersize=9, markeredgecolor="white", label="Risk group")
    limit = max(max(r["predicted"], r["actual"]) for r in rows) + 0.08
    ax.set_xlim(0, limit)
    ax.set_ylim(0, limit)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.legend(frameon=False, labelcolor=MUTED, loc="upper left")
    save_chart(fig, path)


def tenure_calibration_chart(model: dict, path: Path) -> None:
    """Why the model uses log tenure: the straight-line version misjudges new customers."""
    groups = model["cv_calibration_by_tenure"]
    linear, logged = groups["logistic_linear_tenure"], groups["logistic_regression"]
    names = ["0-1", "2-3", "4-6", "7-12", "13-24", "25-48", "49+"]
    fig, ax = new_plot(
        f"Newest customers churn at {linear[0]['actual']:.0%}. Straight-line tenure "
        f"predicted {linear[0]['predicted']:.0%}, log tenure {logged[0]['predicted']:.0%}",
        "Tenure in months", "Churn rate (training set, cross-validated)",
    )
    ax.plot(names, [r["actual"] for r in linear], "o", color=INK, markersize=9, label="Actual")
    ax.plot(names, [r["predicted"] for r in linear], color=ORANGE, linewidth=2,
            label="Predicted, straight-line tenure")
    ax.plot(names, [r["predicted"] for r in logged], color=BLUE, linewidth=2,
            label="Predicted, log tenure (used)")
    ax.set_ylim(0, None)
    ax.legend(frameon=False, labelcolor=MUTED)
    save_chart(fig, path)


def importance_chart(model: dict, path: Path, top_n: int = 8) -> None:
    """The features the model relies on most."""
    rows = model["importance"][:top_n]
    names = [FEATURE_NAMES[row["feature"]] for row in rows]
    fig, ax = new_chart(
        f"{names[0]} and {names[1].lower()} carry most of the prediction",
        "Drop in PR-AUC when the feature is shuffled (test set)", len(rows),
    )
    bars = ax.barh(names, [row["pr_auc_drop"] for row in rows], height=0.5, color=BLUE)
    ax.xaxis.set_major_locator(MultipleLocator(0.05))
    ax.xaxis.set_major_formatter("{x:.2f}")
    ax.bar_label(bars, fmt="%.3f", padding=4, color=INK)
    ax.invert_yaxis()
    ax.margins(x=0.12)
    save_chart(fig, path)


def save_model_charts(scored: pd.DataFrame, model: dict, figures_dir: Path) -> None:
    """Draw every model chart."""
    gains_chart(scored, model, figures_dir / "model_gains.png")
    calibration_chart(model, figures_dir / "model_calibration.png")
    tenure_calibration_chart(model, figures_dir / "model_calibration_by_tenure.png")
    importance_chart(model, figures_dir / "model_importance.png")
