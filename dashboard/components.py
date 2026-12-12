"""Reusable UI components, metric formatters, and Plotly chart builders."""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.config import THEME
from dashboard.data_loader import SourceMetadata

_ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def inject_custom_css() -> None:
    """Load custom CSS stylesheet into the Streamlit page."""
    css_path = _ASSETS_DIR / "style.css"
    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def format_number(value: float | int | None, decimals: int = 0, suffix: str = "") -> str:
    """Format numeric KPI values neutrally (no currency symbol assumed)."""
    if value is None or pd.isna(value):
        return "N/A"
    formatted = f"{float(value):,.{decimals}f}"
    return f"{formatted}{suffix}"


def format_percent(value: float | int | None, decimals: int = 2, signed: bool = False) -> str:
    """Format percentages cleanly with optional sign prefix."""
    if value is None or pd.isna(value):
        return "N/A"
    fmt = f"+.{decimals}f" if signed else f".{decimals}f"
    return f"{float(value):{fmt}}%"


def render_page_header(
    title: str,
    subtitle: str,
    period_label: str | None = None,
    source_meta: SourceMetadata | None = None,
) -> None:
    """Render standardized enterprise header with reporting period and active source badge."""
    badges: list[str] = []
    if period_label:
        badges.append(
            f'<span class="status-pill pill-period">Period: {html.escape(period_label)}</span>'
        )
    if source_meta is not None:
        pill_cls = "pill-oracle" if source_meta.is_oracle else "pill-csv"
        badges.append(
            f'<span class="status-pill {pill_cls}">Source: {html.escape(source_meta.source_mode)}</span>'
        )
    badges_html = "".join(badges)
    st.markdown(
        f"""
        <div class="page-header">
            <div>
                <h1 class="page-header-title">{html.escape(title)}</h1>
                <p class="page-header-subtitle">{html.escape(subtitle)}</p>
            </div>
            <div class="header-badges">{badges_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(items: list[dict[str, str]]) -> None:
    """Render a responsive CSS-grid row of enterprise KPI cards without mid-value wrapping."""
    if not items:
        return
    cards_html: list[str] = []
    for item in items:
        accent = item.get("accent", "primary")
        accent_cls = (
            "accent-secondary"
            if accent == "secondary"
            else ("accent-navy" if accent == "navy" else "")
        )
        label = html.escape(str(item.get("label", "")))
        value = html.escape(str(item.get("value", "N/A")))
        sub = html.escape(str(item.get("sub", "")))
        sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
        cards_html.append(
            f"""
            <div class="kpi-card {accent_cls}">
                <div>
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value" title="{value}">{value}</div>
                </div>
                {sub_html}
            </div>
            """.strip()
        )
    st.markdown(f'<div class="kpi-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)


def render_info_banner(title: str, body: str, tone: str = "info") -> None:
    """Render an informational, warning, or verified callout card."""
    tone_cls = "tone-warn" if tone == "warn" else ("tone-success" if tone == "success" else "")
    st.markdown(
        f"""
        <div class="insight-callout {tone_cls}">
            <div class="insight-callout-title">{html.escape(title)}</div>
            <div class="insight-callout-body">{html.escape(body)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(message: str = "No records match the active filter selection.") -> None:
    """Show a clean empty-state notice instead of broken charts."""
    render_info_banner(
        title="No Matching Records",
        body=f"{message} Click 'Clear Filters' in the sidebar to restore the full dataset.",
        tone="warn",
    )


def _apply_enterprise_layout(
    fig: go.Figure,
    title: str,
    xaxis_title: str | None = None,
    yaxis_title: str | None = None,
    height: int = 360,
    show_legend: bool = True,
) -> go.Figure:
    """Apply uniform typography, spacing, gridlines, and hover tooltips to Plotly figures."""
    fig.update_layout(
        title={
            "text": title,
            "x": 0.01,
            "xanchor": "left",
            "font": {"size": 15, "color": THEME.sidebar_bg, "family": THEME.font_family},
        },
        font={"family": THEME.font_family, "size": 12, "color": THEME.text},
        paper_bgcolor=THEME.card_bg,
        plot_bgcolor=THEME.card_bg,
        height=height,
        margin={"l": 20, "r": 20, "t": 54, "b": 46},
        showlegend=show_legend,
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.16,
            "xanchor": "center",
            "x": 0.5,
            "font": {"size": 11, "color": THEME.muted_text},
        },
        hoverlabel={
            "bgcolor": THEME.sidebar_bg,
            "bordercolor": THEME.secondary,
            "font": {"color": "#FFFFFF", "family": THEME.font_family, "size": 12},
        },
    )
    fig.update_xaxes(
        title=xaxis_title,
        showgrid=False,
        linecolor=THEME.border,
        tickfont={"color": THEME.muted_text, "size": 11},
        title_font={"color": THEME.muted_text, "size": 11},
    )
    fig.update_yaxes(
        title=yaxis_title,
        gridcolor=THEME.border,
        zerolinecolor=THEME.border,
        tickfont={"color": THEME.muted_text, "size": 11},
        title_font={"color": THEME.muted_text, "size": 11},
    )
    return fig


def make_line_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    y_label: str,
    secondary_y_col: str | None = None,
    secondary_name: str | None = None,
    primary_name: str | None = None,
    height: int = 360,
    y_format: str = ",.0f",
) -> go.Figure:
    """Create a responsive Plotly line chart with optional benchmark/moving-average overlay."""
    fig = go.Figure()
    if not df.empty:
        fig.add_trace(
            go.Scatter(
                x=df[x_col],
                y=df[y_col],
                name=primary_name or y_label,
                mode="lines+markers",
                line={"color": THEME.primary, "width": 2.8},
                marker={"size": 7, "color": THEME.primary},
                hovertemplate="%{x}<br>" + (primary_name or y_label) + f": %{{y:{y_format}}}<extra></extra>",
            )
        )
        if secondary_y_col and secondary_y_col in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df[x_col],
                    y=df[secondary_y_col],
                    name=secondary_name or secondary_y_col,
                    mode="lines",
                    line={"color": THEME.secondary, "width": 2.0, "dash": "dash"},
                    hovertemplate="%{x}<br>" + (secondary_name or secondary_y_col) + f": %{{y:{y_format}}}<extra></extra>",
                )
            )
    _apply_enterprise_layout(
        fig,
        title=title,
        xaxis_title="Period",
        yaxis_title=y_label,
        height=height,
        show_legend=bool(secondary_y_col),
    )
    fig.update_yaxes(tickformat=y_format)
    fig.update_layout(hovermode="x unified")
    return fig


def make_horizontal_bar_chart(
    df: pd.DataFrame,
    label_col: str,
    value_col: str,
    title: str,
    x_label: str,
    color: str | None = None,
    height: int = 360,
    value_format: str = ",.2f",
    text_col: str | None = None,
) -> go.Figure:
    """Create a clean horizontal bar chart ordered so largest bars appear at the top."""
    fig = go.Figure()
    if not df.empty:
        ordered = df.iloc[::-1].copy()
        text_vals = (
            ordered[text_col]
            if text_col and text_col in ordered.columns
            else ordered[value_col].map(lambda v: f"{float(v):{value_format}}")
        )
        fig.add_trace(
            go.Bar(
                x=ordered[value_col],
                y=ordered[label_col],
                orientation="h",
                marker={"color": color or THEME.primary},
                text=text_vals,
                textposition="auto",
                hovertemplate="%{y}<br>" + x_label + f": %{{x:{value_format}}}<extra></extra>",
            )
        )
    _apply_enterprise_layout(
        fig,
        title=title,
        xaxis_title=x_label,
        yaxis_title=None,
        height=height,
        show_legend=False,
    )
    fig.update_xaxes(showgrid=True, gridcolor=THEME.border, tickformat=value_format)
    fig.update_yaxes(showgrid=False, automargin=True)
    return fig


def make_vertical_bar_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    y_label: str,
    color_col: str | None = None,
    height: int = 350,
    y_format: str = ",.2f",
) -> go.Figure:
    """Create a vertical bar chart with conditional corporate colors (e.g., positive vs negative)."""
    fig = go.Figure()
    if not df.empty:
        if color_col and color_col in df.columns:
            colors = df[color_col].tolist()
        else:
            colors = [THEME.primary if float(v) >= 0 else THEME.accent_danger for v in df[y_col].fillna(0)]
        fig.add_trace(
            go.Bar(
                x=df[x_col],
                y=df[y_col],
                marker={"color": colors},
                hovertemplate="%{x}<br>" + y_label + f": %{{y:{y_format}}}<extra></extra>",
            )
        )
    _apply_enterprise_layout(fig, title=title, xaxis_title=None, yaxis_title=y_label, height=height, show_legend=False)
    fig.update_yaxes(tickformat=y_format)
    return fig


def make_donut_chart(
    df: pd.DataFrame,
    names_col: str,
    values_col: str,
    title: str,
    height: int = 350,
    colors: list[str] | tuple[str, ...] | None = None,
) -> go.Figure:
    """Create an accessible donut chart with share percentages and clear legend."""
    fig = go.Figure()
    if not df.empty:
        palette = list(colors or THEME.chart_sequence)
        fig.add_trace(
            go.Pie(
                labels=df[names_col],
                values=df[values_col],
                hole=0.58,
                marker={"colors": palette[: len(df)], "line": {"color": "#FFFFFF", "width": 2}},
                textinfo="percent",
                hovertemplate="%{label}<br>Value: %{value:,.2f}<br>Share: %{percent}<extra></extra>",
            )
        )
    _apply_enterprise_layout(fig, title=title, height=height, show_legend=True)
    fig.update_layout(
        legend={"orientation": "h", "yanchor": "top", "y": -0.06, "xanchor": "center", "x": 0.5}
    )
    return fig
