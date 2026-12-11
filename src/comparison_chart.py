from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


COMPARISON_METRICS = ["Koszt [PLN]", "ETA [h]", "CO2e [kg]", "Ryzyko opóźnienia [%]", "TOPSIS"]


def build_comparison_chart(table: pd.DataFrame, limit: int = 30) -> go.Figure:
    """Preload independently sorted metrics for immediate browser-side changes."""
    figure = go.Figure()
    buttons = []
    orders = []
    for index, metric in enumerate(COMPARISON_METRICS):
        ordered = table.sort_values([metric, "Wariant"], ascending=[metric != "TOPSIS", True]).head(limit)
        labels = ordered["Wariant"].tolist()
        orders.append(labels)
        figure.add_trace(go.Bar(
            x=ordered[metric].tolist(), y=labels, orientation="h",
            name=metric, visible=index == 0, marker_color="#0b6e99",
        ))
        buttons.append({
            "label": metric, "method": "update",
            "args": [
                {"visible": [trace_index == index for trace_index in range(len(COMPARISON_METRICS))]},
                {"xaxis.title.text": metric, "xaxis.autorange": True,
                 "yaxis.categoryarray": labels, "yaxis.categoryorder": "array", "yaxis.autorange": "reversed"},
            ],
        })
    figure.update_layout(
        updatemenus=[{
            "buttons": buttons, "x": 0, "y": 1.15, "xanchor": "left",
            "bgcolor": "#f8fafc", "bordercolor": "#94a3b8",
            "font": {"color": "#0f172a", "size": 13},
        }],
        xaxis_title=COMPARISON_METRICS[0],
        yaxis={"type": "category", "categoryorder": "array", "categoryarray": orders[0], "autorange": "reversed"},
        showlegend=False, height=max(420, len(orders[0]) * 32), margin={"t": 80},
    )
    return figure
