"""Plotly charts for the dashboard. Titles are written by the page, next to the chart."""

import pandas as pd
import plotly.graph_objects as go

BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
DASHED = {"color": MUTED, "width": 1.5, "dash": "dash"}


def styled(fig: go.Figure, height: int, x_title: str = "", y_title: str = "") -> go.Figure:
    """Shared look: light grid, legend on top, no plot border."""
    fig.update_layout(
        height=height, margin={"l": 10, "r": 20, "t": 40, "b": 10}, plot_bgcolor="white",
        font={"color": INK, "size": 14}, bargap=0.45, bargroupgap=0.08,
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        hoverlabel={"bgcolor": "white"},
    )
    axis = {"gridcolor": GRID, "linecolor": BASELINE, "zeroline": False, "automargin": True}
    fig.update_xaxes(title=x_title, **axis)
    fig.update_yaxes(title=y_title, **axis)
    return fig


def rate_bars(rows: list[dict], average: float, average_name: str) -> go.Figure:
    """Churn rate for each customer group, with the average as a dashed line."""
    fig = go.Figure(
        go.Bar(
            y=[row["group"] for row in rows], x=[row["churn_rate"] for row in rows],
            customdata=[[row["customers"], row["churned"]] for row in rows],
            orientation="h", marker_color=BLUE, texttemplate="%{x:.1%}",
            textposition="outside", cliponaxis=False,
            hovertemplate="%{y}<br>Churn rate %{x:.1%}<br>"
            "%{customdata[1]:,} of %{customdata[0]:,} customers<extra></extra>",
        )
    )
    fig.add_vline(
        x=average, line=DASHED, annotation_text=f"{average_name} {average:.1%}",
        annotation_position="top", annotation_font_color=MUTED,
    )
    styled(fig, 130 + 48 * len(rows), "Churn rate")
    fig.update_xaxes(tickformat=".0%", rangemode="tozero")
    fig.update_yaxes(autorange="reversed", type="category", showgrid=False)
    return fig


def paired_bars(names, first, second, series_names) -> go.Figure:
    """Churn rate for two kinds of customer side by side."""
    fig = go.Figure()
    for values, name, color in zip((first, second), series_names, (BLUE, ORANGE)):
        fig.add_bar(
            y=names, x=values, name=name, orientation="h", marker_color=color,
            texttemplate="%{x:.1%}", textposition="outside", cliponaxis=False,
            hovertemplate="%{y}<br>" + name + ": %{x:.1%}<extra></extra>",
        )
    styled(fig, 110 + 68 * len(names), "Churn rate")
    fig.update_xaxes(tickformat=".0%", rangemode="tozero")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return fig


def lift_bars(top: list[dict]) -> go.Figure:
    """How many times more churners the model finds than a random pick."""
    fig = go.Figure(
        go.Bar(
            x=[f"Riskiest {row['fraction']:.0%}" for row in top],
            y=[row["lift"] for row in top],
            customdata=[[row["churners_caught"], row["customers"]] for row in top],
            marker_color=BLUE, width=0.35, texttemplate="%{y:.1f}x", textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>Lift %{y:.2f}x<br>"
            "%{customdata[0]:,} churners in %{customdata[1]:,} customers<extra></extra>",
        )
    )
    fig.add_hline(
        y=1, line=DASHED, annotation_text="Random pick 1.0x", annotation_position="top right",
        annotation_font_color=MUTED,
    )
    styled(fig, 380, y_title="Lift over random")
    fig.update_yaxes(rangemode="tozero")
    fig.update_xaxes(showgrid=False)
    return fig


def calibration_dots(rows: list[dict]) -> go.Figure:
    """Predicted risk against actual churn for ten equal groups."""
    limit = max(max(row["predicted"], row["actual"]) for row in rows) + 0.06
    fig = go.Figure()
    fig.add_scatter(x=[0, limit], y=[0, limit], mode="lines", line=DASHED,
                    name="Perfect prediction", hoverinfo="skip")
    fig.add_scatter(
        x=[row["predicted"] for row in rows], y=[row["actual"] for row in rows],
        mode="markers", marker={"color": BLUE, "size": 11, "line": {"color": "white", "width": 2}},
        name="Risk group", customdata=[row["customers"] for row in rows],
        hovertemplate="Predicted %{x:.1%}<br>Actual %{y:.1%}<br>"
        "%{customdata:,} customers<extra></extra>",
    )
    styled(fig, 380, "Average predicted risk", "Actual churn rate")
    fig.update_xaxes(tickformat=".0%", range=[0, limit])
    fig.update_yaxes(tickformat=".0%", range=[-0.02, limit])
    return fig


def profit_lines(curve: pd.DataFrame, best_share: float, best_profit: float) -> go.Figure:
    """Projected net profit as more customers are contacted."""
    fig = go.Figure()
    series = [
        ("backtest", "Ranked by model, using who actually churned", {"color": ORANGE, "width": 2}),
        ("expected", "Ranked by model, using predicted risk", {"color": BLUE, "width": 2}),
        ("random", "Random order", DASHED),
    ]
    for column, name, line in series:
        fig.add_scatter(
            x=curve["share_targeted"], y=curve[column], mode="lines", name=name, line=line,
            hovertemplate="%{y:$,.0f}<extra>" + name + "</extra>",
        )
    fig.add_hline(y=0, line={"color": INK, "width": 1})
    # keep the label inside the plot when the best share is close to 0% or 100%
    side = "right" if best_share < 0.05 else "left" if best_share > 0.95 else "center"
    fig.add_scatter(
        x=[best_share], y=[best_profit], mode="markers+text", text=[f"Best: {best_share:.1%}"],
        textposition=f"top {side}", cliponaxis=False, showlegend=False, hoverinfo="skip",
        marker={"color": BLUE, "size": 12, "line": {"color": "white", "width": 2}},
    )
    styled(fig, 460, "Share of customers contacted, highest expected profit first",
           "Projected net profit per 1,000 customers (scaled)")
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(tickformat=".0%", hoverformat=".1%", range=[0, 1])
    # leave room above the peak so its label does not run into the legend
    lines = curve[["expected", "backtest", "random"]]
    low, high = lines.min().min(), lines.max().max()
    room = max(high - low, 1) * 0.12
    fig.update_yaxes(tickformat="$,.0f", range=[low - room / 2, high + room])
    return fig


def sample_size_line(sizes: pd.DataFrame, chosen: float, total: int, available: int) -> go.Figure:
    """Customers needed as the smallest drop to detect changes."""
    fig = go.Figure(
        go.Scatter(
            x=sizes["points"], y=sizes["total"], mode="lines", line={"color": BLUE, "width": 2},
            hovertemplate="%{x:.0f}-point drop<br>%{y:,} customers<extra></extra>",
        )
    )
    fig.add_hline(
        y=available, line=DASHED, annotation_text=f"Customers available now, about {available:,}",
        annotation_position="top right", annotation_font_color=MUTED,
    )
    fig.add_scatter(
        x=[chosen], y=[total], mode="markers+text", text=[f"{total:,}"],
        textposition="bottom center", cliponaxis=False, showlegend=False, hoverinfo="skip",
        marker={"color": BLUE, "size": 12, "line": {"color": "white", "width": 2}},
    )
    styled(fig, 400, "Smallest drop in churn to detect (points)", "Customers needed, both groups")
    fig.update_layout(showlegend=False)
    fig.update_yaxes(tickformat=",", rangemode="tozero")
    return fig
