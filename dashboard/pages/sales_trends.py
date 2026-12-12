"""Page 2: Sales Trends."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from dashboard.calculations import (
    compute_monthly_trend,
    get_peak_and_lowest_months,
)
from dashboard.components import (
    format_number,
    format_percent,
    make_line_chart,
    make_vertical_bar_chart,
    render_empty_state,
    render_info_banner,
    render_kpi_row,
    render_page_header,
)
from dashboard.data_loader import SourceMetadata


def render(
    filtered_df: pd.DataFrame,
    full_df: pd.DataFrame,
    source_meta: SourceMetadata,
    period_label: str,
    selected_regions: list[str],
    exclude_returns: bool,
    snapshots: dict[str, pd.DataFrame],
    quality_artifacts: dict[str, Any],
) -> None:
    """Render Page 2 — Monthly Revenue, Growth, Orders, and Units Trends."""
    del full_df, selected_regions, exclude_returns, snapshots, quality_artifacts
    render_page_header(
        title="Sales Trends & Seasonality",
        subtitle="Monthly revenue progression, month-over-month growth %, order count, and unit volume dynamics.",
        period_label=period_label,
        source_meta=source_meta,
    )

    if filtered_df.empty:
        render_empty_state()
        return

    monthly_df = compute_monthly_trend(filtered_df)
    extremes = get_peak_and_lowest_months(monthly_df)
    peak = extremes["peak"] or {}
    low_full = extremes["lowest_full"] or {}
    low_overall = extremes["lowest_overall"] or {}

    render_kpi_row(
        [
            {
                "label": "Peak Sales Month",
                "value": f"{peak.get('year_month', 'N/A')}",
                "sub": f"Sales: {format_number(peak.get('total_sales'), 2)} ({format_number(peak.get('total_orders'))} orders)",
                "accent": "secondary",
            },
            {
                "label": "Lowest Full Month",
                "value": f"{low_full.get('year_month', 'N/A')}",
                "sub": f"Sales: {format_number(low_full.get('total_sales'), 2)} ({format_number(low_full.get('observed_days'))} active days)",
                "accent": "primary",
            },
            {
                "label": "Lowest Overall Month",
                "value": f"{low_overall.get('year_month', 'N/A')}",
                "sub": (
                    f"Partial ({format_number(low_overall.get('observed_days'))} days): {format_number(low_overall.get('total_sales'), 2)}"
                    if low_overall.get("is_partial_month")
                    else f"Sales: {format_number(low_overall.get('total_sales'), 2)}"
                ),
                "accent": "navy",
            },
            {
                "label": "Months Covered",
                "value": format_number(len(monthly_df)),
                "sub": f"Cumulative: {format_number(monthly_df['running_total_sales'].iloc[-1] if not monthly_df.empty else 0, 2)}",
                "accent": "primary",
            },
        ]
    )

    col_a, col_b = st.columns(2, gap="medium")
    with col_a:
        rev_fig = make_line_chart(
            monthly_df,
            x_col="year_month",
            y_col="total_sales",
            secondary_y_col="moving_avg_3m_sales",
            primary_name="Monthly Net Sales",
            secondary_name="3M Moving Avg",
            title="Monthly Revenue & 3-Month Moving Average",
            y_label="Net Sales",
            height=360,
            y_format=",.0f",
        )
        st.plotly_chart(rev_fig, use_container_width=True)

    with col_b:
        mom_df = monthly_df.dropna(subset=["mom_growth_pct"]).copy()
        mom_fig = make_vertical_bar_chart(
            mom_df,
            x_col="year_month",
            y_col="mom_growth_pct",
            title="Month-over-Month (MoM) Revenue Growth %",
            y_label="MoM Growth %",
            height=360,
            y_format=".2f",
        )
        st.plotly_chart(mom_fig, use_container_width=True)

    col_c, col_d = st.columns(2, gap="medium")
    with col_c:
        orders_fig = make_line_chart(
            monthly_df,
            x_col="year_month",
            y_col="total_orders",
            primary_name="Distinct Orders",
            title="Monthly Order Volume Trend",
            y_label="Orders",
            height=340,
            y_format=",.0f",
        )
        st.plotly_chart(orders_fig, use_container_width=True)

    with col_d:
        units_fig = make_line_chart(
            monthly_df,
            x_col="year_month",
            y_col="units_sold",
            primary_name="Units Sold",
            title="Monthly Units Sold Trend",
            y_label="Units Sold",
            height=340,
            y_format=",.0f",
        )
        st.plotly_chart(units_fig, use_container_width=True)

    if any(monthly_df["is_partial_month"]):
        partial_months = ", ".join(monthly_df.loc[monthly_df["is_partial_month"], "year_month"].tolist())
        render_info_banner(
            title="Partial Month & YoY Comparison Caveat",
            body=(
                f"Month(s) [{partial_months}] contain fewer than 15 active days (2011-12 ends on 2011-12-09). "
                "Because only December overlaps between 2010 and 2011 (and 2011-12 is truncated), full-year YoY comparisons are not supported."
            ),
            tone="warn",
        )

    display_df = monthly_df[
        [
            "year_month",
            "observed_days",
            "total_orders",
            "units_sold",
            "total_sales",
            "avg_order_value",
            "mom_growth_pct",
            "running_total_sales",
            "moving_avg_3m_sales",
        ]
    ].copy()
    display_df.columns = [
        "Year-Month",
        "Active Days",
        "Orders",
        "Units Sold",
        "Net Sales",
        "AOV",
        "MoM Growth %",
        "Running Total Sales",
        "3M Moving Avg",
    ]
    display_df["MoM Growth %"] = display_df["MoM Growth %"].map(lambda v: format_percent(v, 2, signed=True))
    st.subheader("Monthly Performance Breakdown")
    st.dataframe(display_df, use_container_width=True, hide_index=True)
