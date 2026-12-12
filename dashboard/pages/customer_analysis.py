"""Page 5: Customer Analysis."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from dashboard.calculations import compute_customer_analysis, compute_kpis
from dashboard.components import (
    format_number,
    format_percent,
    make_donut_chart,
    make_vertical_bar_chart,
    render_empty_state,
    render_info_banner,
    render_kpi_row,
    render_page_header,
)
from dashboard.config import THEME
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
    """Render Page 5 — Unique Customers, Anonymous Gap, Quartiles, and Cohorts."""
    del full_df, selected_regions, exclude_returns, quality_artifacts
    render_page_header(
        title="Customer Analysis",
        subtitle="Unique identified accounts, anonymous transaction share, spend quartiles (NTILE 4), and first-order cohorts.",
        period_label=period_label,
        source_meta=source_meta,
    )

    if filtered_df.empty:
        render_empty_state()
        return

    kpis = compute_kpis(filtered_df)
    cust = compute_customer_analysis(
        filtered_df,
        quartiles_snapshot=snapshots.get("customer_quartiles_summary"),
    )
    split_df = cust["split_df"]
    quartiles_df = cust["quartiles_df"]
    cohorts_df = cust["cohorts_df"]

    ident_sales = float(
        split_df.loc[split_df["customer_type"] == "Identified", "total_sales"].sum()
    ) if not split_df.empty else 0.0
    q1_share = (
        float(quartiles_df.loc[quartiles_df["spend_quartile"] == 1, "share_of_identified_pct"].sum())
        if not quartiles_df.empty and "share_of_identified_pct" in quartiles_df.columns
        else 0.0
    )

    render_kpi_row(
        [
            {
                "label": "Unique Customers",
                "value": format_number(cust["unique_customers"]),
                "sub": "Identified CustomerIDs (excl. UNKNOWN)",
                "accent": "primary",
            },
            {
                "label": "Identified Customer Sales",
                "value": format_number(ident_sales, 2),
                "sub": format_percent(100.0 - cust["anonymous_sales_pct"], 2) + " of net sales",
                "accent": "secondary",
            },
            {
                "label": "Anonymous (UNKNOWN) Share",
                "value": format_percent(cust["anonymous_sales_pct"], 2),
                "sub": f"{format_percent(cust['anonymous_line_pct'], 2)} of order lines",
                "accent": "navy",
            },
            {
                "label": "Top Quartile (Q1) Share",
                "value": format_percent(q1_share, 2),
                "sub": "Share of identified customer revenue",
                "accent": "primary",
            },
        ]
    )

    render_info_banner(
        title="Missing CustomerID Limitation (Honest Attribution)",
        body=(
            f"{format_percent(cust['anonymous_line_pct'], 2)} of filtered order lines ({format_percent(cust['anonymous_sales_pct'], 2)} of net sales; "
            "135,080 raw lines overall) lack a CustomerID and were standardized to 'UNKNOWN' rather than deleted. "
            "Spend quartiles and first-order cohorts exclude 'UNKNOWN' so all 135k anonymous lines do not collapse into one synthetic top customer."
        ),
        tone="warn",
    )

    col_left, col_right = st.columns([1.0, 1.25], gap="medium")
    with col_left:
        split_donut = make_donut_chart(
            split_df,
            names_col="customer_type",
            values_col="total_sales",
            title="Identified vs Anonymous Net Sales Split",
            height=360,
            colors=[THEME.primary, THEME.accent_amber],
        )
        st.plotly_chart(split_donut, use_container_width=True)

    with col_right:
        if not quartiles_df.empty:
            q_plot = quartiles_df.copy()
            q_plot["quartile_label"] = "Q" + q_plot["spend_quartile"].astype(str)
            q_fig = make_vertical_bar_chart(
                q_plot,
                x_col="quartile_label",
                y_col="quartile_total_sales",
                title="Identified Customer Revenue by Spend Quartile (Q1 = Top 25%)",
                y_label="Total Sales",
                height=360,
                y_format=",.0f",
            )
            st.plotly_chart(q_fig, use_container_width=True)

    if not cohorts_df.empty:
        cohort_fig = make_vertical_bar_chart(
            cohorts_df,
            x_col="cohort_month",
            y_col="total_sales",
            title="Cumulative Net Sales by Customer First-Order Cohort Month",
            y_label="Cohort Total Sales",
            height=340,
            y_format=",.0f",
        )
        st.plotly_chart(cohort_fig, use_container_width=True)

    tab_q, tab_cohort, tab_top = st.tabs(
        ["Spend Quartiles (Q1–Q4)", "First-Order Cohorts", "Top 15 Identified Customers"]
    )
    with tab_q:
        if not quartiles_df.empty:
            q_tbl = quartiles_df.copy()
            q_tbl.columns = [
                "Quartile",
                "Customers",
                "Orders",
                "Units Sold",
                "Min Sales",
                "Max Sales",
                "Avg Sales / Cust",
                "Total Sales",
                "Share of Identified %",
            ]
            st.dataframe(q_tbl, use_container_width=True, hide_index=True)

    with tab_cohort:
        if not cohorts_df.empty:
            c_tbl = cohorts_df.copy()
            c_tbl.columns = ["Cohort Month", "New Customers", "Orders", "Units Sold", "Total Sales"]
            st.dataframe(c_tbl, use_container_width=True, hide_index=True)

    with tab_top:
        top_c = cust["top_customers"].copy()
        if not top_c.empty:
            top_c["first_order_date"] = pd.to_datetime(top_c["first_order_date"]).dt.strftime("%Y-%m-%d")
            top_c.columns = ["Customer ID", "Orders", "Units Sold", "Net Sales", "First Order Date", "Quartile"]
            st.dataframe(top_c, use_container_width=True, hide_index=True)
    del kpis
