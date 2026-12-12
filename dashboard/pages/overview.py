"""Page 1: Executive Overview."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from dashboard.calculations import (
    compute_kpis,
    compute_monthly_trend,
    compute_product_rankings,
    compute_regional_performance,
    compute_sales_composition,
)
from dashboard.components import (
    format_number,
    format_percent,
    make_donut_chart,
    make_horizontal_bar_chart,
    make_line_chart,
    render_empty_state,
    render_info_banner,
    render_kpi_row,
    render_page_header,
)
from dashboard.config import THEME
from dashboard.data_loader import SourceMetadata


def _short_product_label(product_id: str, product_name: str, max_len: int = 28) -> str:
    name = product_name if len(product_name) <= max_len else f"{product_name[: max_len - 1]}…"
    return f"{product_id} | {name}"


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
    """Render Page 1 — Executive Overview."""
    del full_df, snapshots, quality_artifacts
    region_note = ", ".join(selected_regions) if selected_regions else "All Regions"
    ret_note = "Excluding Returns" if exclude_returns else "Including Returns (Net)"
    render_page_header(
        title="Executive Overview",
        subtitle=f"Core commercial KPIs, revenue trajectory, regional concentration, and leading SKUs ({region_note} | {ret_note}).",
        period_label=period_label,
        source_meta=source_meta,
    )

    if filtered_df.empty:
        render_empty_state()
        return

    kpis = compute_kpis(filtered_df)
    render_kpi_row(
        [
            {
                "label": "Total Sales",
                "value": format_number(kpis["total_sales"], decimals=2),
                "sub": f"{format_number(kpis['row_count'])} order lines",
                "accent": "primary",
            },
            {
                "label": "Total Orders",
                "value": format_number(kpis["total_orders"]),
                "sub": "Distinct order IDs",
                "accent": "primary",
            },
            {
                "label": "Units Sold",
                "value": format_number(kpis["units_sold"]),
                "sub": "Net physical & fee units",
                "accent": "secondary",
            },
            {
                "label": "Avg Order Value",
                "value": format_number(kpis["avg_order_value"], decimals=2),
                "sub": "Net sales / distinct order",
                "accent": "secondary",
            },
            {
                "label": "Unique Customers",
                "value": format_number(kpis["unique_customers"]),
                "sub": "Identified accounts (excl. UNKNOWN)",
                "accent": "navy",
            },
            {
                "label": "Return Rate",
                "value": format_percent(kpis["return_rate_pct"], decimals=2),
                "sub": f"{format_number(kpis['return_lines'])} return lines",
                "accent": "navy",
            },
        ]
    )

    monthly_df = compute_monthly_trend(filtered_df)
    regional_df = compute_regional_performance(filtered_df)
    product_data = compute_product_rankings(filtered_df, top_n=10)
    top_prod_df = product_data["by_sales"].copy()
    if not top_prod_df.empty:
        top_prod_df["short_label"] = [
            _short_product_label(pid, pname)
            for pid, pname in zip(top_prod_df["product_id"], top_prod_df["product_name"])
        ]

    comp_data = compute_sales_composition(filtered_df)

    col_left, col_right = st.columns([1.35, 1.0], gap="medium")
    with col_left:
        trend_fig = make_line_chart(
            monthly_df,
            x_col="year_month",
            y_col="total_sales",
            secondary_y_col="moving_avg_3m_sales",
            primary_name="Monthly Net Sales",
            secondary_name="3M Moving Avg",
            title="Monthly Sales Trend & 3-Month Moving Average",
            y_label="Net Sales",
            height=370,
            y_format=",.0f",
        )
        st.plotly_chart(trend_fig, use_container_width=True)

    with col_right:
        reg_fig = make_horizontal_bar_chart(
            regional_df,
            label_col="region",
            value_col="total_sales",
            title="Sales by Region",
            x_label="Net Sales",
            color=THEME.primary,
            height=370,
            value_format=",.0f",
        )
        st.plotly_chart(reg_fig, use_container_width=True)

    col_b_left, col_b_right = st.columns([1.35, 1.0], gap="medium")
    with col_b_left:
        prod_fig = make_horizontal_bar_chart(
            top_prod_df,
            label_col="short_label",
            value_col="total_sales",
            title="Top 10 Products by Net Sales",
            x_label="Net Sales",
            color=THEME.secondary,
            height=390,
            value_format=",.0f",
        )
        st.plotly_chart(prod_fig, use_container_width=True)

    with col_b_right:
        if not comp_data["is_placeholder_category"]:
            cat_df = (
                filtered_df.groupby("category", as_index=False)["sales_amount"]
                .sum()
                .sort_values("sales_amount", ascending=False)
            )
            comp_fig = make_donut_chart(
                cat_df,
                names_col="category",
                values_col="sales_amount",
                title="Sales Contribution by Category",
                height=390,
            )
        else:
            comp_fig = make_donut_chart(
                comp_data["composition_df"],
                names_col="component",
                values_col="sales_amount",
                title="Order Line Composition (Gross Positive vs Returns)",
                height=390,
                colors=[THEME.primary, THEME.accent_danger],
            )
        st.plotly_chart(comp_fig, use_container_width=True)

    if comp_data["is_placeholder_category"]:
        render_info_banner(
            title="Category & Period Scope Note",
            body=(
                "Raw transactional CSV does not provide product categories or cost/profit data "
                "(all rows carry default placeholder category='General Retail' and profit=NULL). "
                "Therefore, no synthetic category split or profit metric is fabricated, and "
                "December 2011 covers 2011-12-01 through 2011-12-09 (9 days)."
            ),
            tone="info",
        )
