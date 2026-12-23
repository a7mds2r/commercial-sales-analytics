"""Plotly chart helpers.

One place for colours, axis titles and number formats, so the six pages look like one
report rather than six different ones.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

BLUE = "#2f6fb0"
RED = "#c0392b"
GREEN = "#2e8b57"
ORANGE = "#d9822b"
GRAY = "#8c8c8c"

LAYOUT = dict(
    template="plotly_white",
    margin=dict(l=10, r=10, t=50, b=10),
    height=340,
    legend=dict(orientation="h", yanchor="top", y=-0.18, x=0),
)


RLM_OPEN, RLM_CLOSE = "\u202b", "\u202c"


def rtl(text: str) -> str:
    """Wrap a title in an explicit right-to-left embedding.

    Chart titles are Arabic with numbers inside them. Without an explicit embedding the SVG
    paragraph is left-to-right and the numbers land at the wrong end of the sentence.
    """
    return f"{RLM_OPEN}{text}{RLM_CLOSE}"


def _finish(fig: go.Figure, title: str, y_title: str | None = None, x_title: str | None = None,
            money_y: bool = False, pct_y: bool = False) -> go.Figure:
    fig.update_layout(title=rtl(title) if title else title, **LAYOUT)
    if money_y:
        fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    if pct_y:
        fig.update_yaxes(tickformat=".0%")
    if y_title:
        fig.update_yaxes(title_text=y_title)
    if x_title:
        fig.update_xaxes(title_text=x_title)
    return fig


def bar(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str,
    y_title: str | None = None,
    x_title: str | None = None,
    color_by_sign: bool = False,
    text_format: str | None = None,
    horizontal: bool = False,
    money_y: bool = False,
    pct_y: bool = False,
) -> go.Figure:
    if df.empty:
        return empty_figure(title)
    colors = [RED if v < 0 else BLUE for v in df[y]] if color_by_sign else BLUE
    if horizontal:
        fig = go.Figure(go.Bar(x=df[y], y=df[x].astype(str), orientation="h",
                               marker_color=colors, texttemplate=text_format, textposition="outside"))
    else:
        fig = go.Figure(go.Bar(x=df[x].astype(str), y=df[y], marker_color=colors,
                               texttemplate=text_format, textposition="outside"))
    fig.update_layout(showlegend=False)
    return _finish(fig, title, y_title, x_title, money_y, pct_y)


def grouped_bar(df: pd.DataFrame, x: str, series: list[str], title: str,
                y_title: str | None = None, barmode: str = "group") -> go.Figure:
    if df.empty:
        return empty_figure(title)
    fig = go.Figure()
    palette = [BLUE, GREEN, ORANGE, RED, GRAY]
    for i, column in enumerate(series):
        fig.add_bar(x=df[x].astype(str), y=df[column], name=column, marker_color=palette[i % len(palette)])
    fig.update_layout(barmode=barmode, showlegend=True)
    return _finish(fig, title, y_title)


def line(df: pd.DataFrame, x: str, ys: list[str], title: str, y_title: str | None = None,
         money_y: bool = False, pct_y: bool = False) -> go.Figure:
    if df.empty:
        return empty_figure(title)
    fig = go.Figure()
    palette = [BLUE, GREEN, ORANGE, RED]
    for i, column in enumerate(ys):
        fig.add_scatter(x=df[x], y=df[column], mode="lines+markers", name=column,
                        line=dict(color=palette[i % len(palette)], width=2), marker=dict(size=4))
    fig.update_layout(showlegend=len(ys) > 1)
    return _finish(fig, title, y_title, money_y=money_y, pct_y=pct_y)


def dual_line(df: pd.DataFrame, x: str, y1: str, y2: str, title: str,
              y1_title: str | None = None, y2_title: str | None = None,
              money: bool = True, pct_second: bool = False,
              names: dict | None = None) -> go.Figure:
    """Two measures with different units on one chart, each with its own axis."""
    if df.empty:
        return empty_figure(title)
    fig = go.Figure()
    names = names or {}
    fig.add_scatter(x=df[x], y=df[y1], name=names.get(y1, y1), mode="lines+markers",
                    line=dict(color=BLUE, width=2), marker=dict(size=4))
    fig.add_scatter(x=df[x], y=df[y2], name=names.get(y2, y2), mode="lines+markers", yaxis="y2",
                    line=dict(color=GREEN, width=2, dash="dot"), marker=dict(size=4))
    fmt = dict(tickprefix="$", tickformat=",.0f") if money else {}
    fmt2 = dict(tickformat=".1%") if pct_second else fmt
    fig.update_layout(
        yaxis=dict(title=y1_title, **fmt),
        yaxis2=dict(title=y2_title, overlaying="y", side="right", showgrid=False, **fmt2),
        showlegend=True,
    )
    return _finish(fig, title)


def scatter(df: pd.DataFrame, x: str, y: str, title: str, color: str | None = None,
            x_title: str | None = None, y_title: str | None = None, log_x: bool = False,
            hover: list[str] | None = None, pct_y: bool = False,
            labels: dict | None = None) -> go.Figure:
    if df.empty:
        return empty_figure(title)
    fig = px.scatter(df, x=x, y=y, color=color, hover_data=hover, log_x=log_x, labels=labels or {},
                     color_discrete_sequence=[BLUE, GREEN, ORANGE, RED, GRAY])
    fig.add_hline(y=0, line_width=1, line_color="black")
    return _finish(fig, title, y_title, x_title, pct_y=pct_y)


def histogram(df: pd.DataFrame, x: str, title: str, nbins: int = 40,
              x_title: str | None = None, y_title: str | None = None) -> go.Figure:
    """Distribution of a numeric column (plotly histogram, numeric axis)."""
    if df.empty:
        return empty_figure(title)
    fig = go.Figure(go.Histogram(x=df[x], nbinsx=nbins, marker_color=BLUE))
    fig.update_layout(showlegend=False)
    return _finish(fig, title, y_title, x_title)


def heatmap(df: pd.DataFrame, index: str, columns: str, values: str, title: str,
            label: str = "") -> go.Figure:
    if df.empty:
        return empty_figure(title)
    pivot = df.pivot(index=index, columns=columns, values=values)
    if "band_order" in df.columns:
        order = df.drop_duplicates(columns).sort_values("band_order")[columns].tolist()
        pivot = pivot.reindex(columns=[c for c in order if c in pivot.columns])
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=[str(c) for c in pivot.columns], y=[str(i) for i in pivot.index],
        colorscale="RdYlGn", zmid=0, colorbar=dict(title=label), texttemplate="%{z:+.1f}",
    ))
    return _finish(fig, title)


def empty_figure(title: str = "لا توجد بيانات مطابقة للفلاتر") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=title, showarrow=False, font=dict(size=14, color=GRAY))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _finish(fig, "")


def empty_state() -> None:
    import streamlit as st
    st.info("لا توجد بيانات مطابقة للفلاتر الحالية. جرّب توسيع نطاق التاريخ أو إزالة بعض الفلاتر.")
