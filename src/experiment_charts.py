"""Sample size chart for the experiment step."""

from pathlib import Path

from src.charts import BLUE, INK, MUTED, new_chart, save_chart


def sample_size_chart(experiment: dict, path: Path) -> None:
    """Customers needed for each effect size, against the size of the targeted segment."""
    rows = experiment["sample_sizes"]
    main = next(row for row in rows if row["is_main"])
    available = experiment["segment"]["available_now_scaled"]
    fig, ax = new_chart(
        f"Detecting a {main['mde'] * 100:.0f}-point drop takes {main['total']:,} customers, "
        "which fits in today's segment",
        f"Customers needed in both arms together, by smallest drop in churn to detect "
        f"(break-even is {experiment['break_even_drop'] * 100:.1f} points)",
        len(rows),
    )
    names = [f"{row['mde'] * 100:.0f} points" for row in rows]
    bars = ax.barh(names, [row["total"] for row in rows], height=0.5, color=BLUE)
    # white background so the dashed line does not run through a number
    background = {"facecolor": "white", "edgecolor": "none", "pad": 1.5}
    ax.bar_label(bars, fmt="{:,.0f}", padding=5, color=INK, bbox=background, zorder=4)
    ax.axvline(available, color=MUTED, linewidth=1.5, linestyle=(0, (4, 3)), zorder=3)
    ax.annotate(
        f"Targeted segment, about {available:,} (scaled estimate)",
        xy=(available, 1), xycoords=("data", "axes fraction"), xytext=(0, 5),
        textcoords="offset points", ha="left", color=MUTED, fontsize=9,
    )
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.invert_yaxis()
    ax.margins(x=0.12)
    save_chart(fig, path)
