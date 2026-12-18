"""Profit curve chart for the targeting step."""

from pathlib import Path

import pandas as pd
from matplotlib.ticker import FuncFormatter, PercentFormatter

from src.charts import BLUE, INK, MUTED, ORANGE, new_plot, save_chart


def dollars(value: float, _position=None) -> str:
    """-5000 -> '-$5,000'."""
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def profit_curve_chart(curve: pd.DataFrame, targeting: dict, path: Path) -> None:
    """Projected net profit as more customers are contacted."""
    plan = targeting["plans"]["expected_profit_above_zero"]
    share, best = plan["targeted_share"], plan["expected_net_scaled_per_1000"]
    everyone = targeting["plans"]["everyone"]["expected_net_scaled_per_1000"]
    fig, ax = new_plot(
        f"Contacting the best {share:.0%} is projected to earn {dollars(best)} per 1,000 "
        f"customers,\ncontacting everyone to lose {dollars(abs(everyone))}",
        "Share of customers contacted, highest expected profit first",
        f"PROJECTED net profit, scaled per 1,000 customers\n"
        f"(from {targeting['test_customers']:,} test customers)",
    )
    ax.axhline(0, color=INK, linewidth=0.8)
    ax.plot(curve["share_targeted"], curve["backtest"], color=ORANGE, linewidth=2,
            label="Ranked by model, using who actually churned")
    ax.plot(curve["share_targeted"], curve["expected"], color=BLUE, linewidth=2,
            label="Ranked by model, using predicted risk")
    ax.plot(curve["share_targeted"], curve["random"], color=MUTED, linewidth=1.5,
            linestyle=(0, (4, 3)), label="Random order")
    ax.plot(share, best, "o", color=BLUE, markersize=9, markeredgecolor="white", zorder=5)
    ax.annotate(f"Best: {share:.0%}", (share, best), xytext=(0, 14),
                textcoords="offset points", ha="center", color=INK)
    ax.margins(y=0.1)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(FuncFormatter(dollars))
    ax.legend(frameon=False, labelcolor=MUTED, loc="lower left")
    save_chart(fig, path)
