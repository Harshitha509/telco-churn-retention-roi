"""Shared chart style and the bar charts used by more than one step."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

def pct(rate: float) -> str:
    """0.2654 -> '26.5%'."""
    return f"{rate:.1%}"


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
