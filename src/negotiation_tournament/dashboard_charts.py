"""Coordinated Plotly views of evaluator summaries."""

import plotly.graph_objects as go

from .dashboard_data import NAMES

LABELS = list(NAMES.values())
COLORS = ["#0D9488", "#2563EB", "#B45309", "#7954C7"]
RATE = "agreement_percent"
ROUNDS = "rounds_to_agreement_mean"


def number(value, suffix="", digits=2):
    return "N/A" if value is None else f"{value:.{digits}f}{suffix}"


def comparison(rows, key):
    rate = key == RATE
    values = [r[key] for r in rows]
    labels = [number(v, "%" if rate else "") for v in values]
    counts = [r["sessions" if rate else "agreements"] for r in rows]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=LABELS,
            orientation="h",
            marker_color=COLORS,
            customdata=counts,
            hovertemplate="%{y} · %{x:.4f}"
            + ("%" if rate else " rounds")
            + " · n=%{customdata}<extra></extra>",
        )
    )
    for name, value, label, count in zip(LABELS, values, labels, counts, strict=True):
        fig.add_annotation(
            x=0,
            y=name,
            xanchor="left",
            xshift=5,
            text=f"{label} · n={count}",
            showarrow=False,
            bgcolor="#F8FAFC",
            font_color="#0F172A",
            borderpad=3,
        )
    fig.update_xaxes(
        title="Agreement rate (%)" if rate else "Offer rounds to agreement",
        range=[0, 100]
        if rate
        else [0, max([v for v in values if v is not None] or [1]) * 1.08],
    )
    fig.update_yaxes(autorange="reversed", automargin=True)
    fig.update_layout(height=252, margin=dict(t=6, b=42, l=0, r=12), bargap=0.3)
    return fig


def matrix(rows, key):
    rate = key == RATE
    grid = [rows[i : i + 4] for i in range(0, 16, 4)]
    values = [[r[key] for r in line] for line in grid]
    limit = 100 if rate else max([r[key] for r in rows if r[key] is not None] or [1])
    fig = go.Figure(
        go.Heatmap(
            x=LABELS,
            y=LABELS,
            z=values,
            zmin=0,
            zmax=limit,
            colorscale=["#E0F2FE", "#075985" if rate else "#115E59"],
            xgap=3,
            ygap=3,
            showscale=False,
            hoverinfo="skip",
        )
    )
    for i, line in enumerate(grid):
        for j, r in enumerate(line):
            v = r[key]
            label = number(v, "%" if rate else "")
            fig.add_annotation(
                x=LABELS[j],
                y=LABELS[i],
                text=label,
                showarrow=False,
                font=dict(
                    color="white" if v is not None and v > limit * 0.58 else "#0F172A",
                    size=12,
                ),
                hovertext=f"Buyer {LABELS[i]} · Seller {LABELS[j]}<br>{r['agreements']} agreements / {r['sessions']} sessions<br>{label}"
                + ("" if rate else " rounds"),
            )
    fig.update_layout(
        height=322, plot_bgcolor="#E5E7EB", margin=dict(t=4, l=0, r=0, b=0)
    )
    fig.update_yaxes(title="Buyer", autorange="reversed", automargin=True)
    fig.update_xaxes(title="Seller", tickangle=-22, automargin=True)
    return fig
