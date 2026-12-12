"""Page 4: Product Analysis."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.calculations import compute_kpis, compute_product_rankings
from dashboard.components import (
    format_number,
    format_percent,
    make_horizontal_bar_chart,
    render_empty_state,
    render_info_banner,
    render_kpi_row,
    render_page_header,
)
from dashboard.config import THEME
from dashboard.data_loader import SourceMetadata


def _short_label(product_id: str, product_name: str, max_len: int = 28) -> str:
    name = product_name if len(product_name) <= max_len else f"{product_name[: max_len - 1]}…"
    return f"{product_id} | {name}"


def _make_volume_vs_revenue_scatter(all_products: pd.DataFrame) -> go.Figure:
    """Create a Plotly scatter comparing unit volume vs net revenue across leading SKUs."""
    top50 = all_products.head(50).copy()
    fig = go.Figure()
    if not top50.empty:
        fig.add_trace(
            go.Scatter(
                x=top50["units_sold"],
                y=top50["total_sales"],
                mode="markers",
                text=top50["product_id"] + " — " + top50["product_name"],
                marker={
                    "size": 10,
                    "color": top50["total_orders"],
                    "colorscale": [[0.0, "#93C5FD"], [0.5, THEME.primary], [1.0, THEME.sidebar_bg]],
                    "showscale": True,
                    "colorbar": {"title": "Orders"},
                    "line": {"width": 1, "color": "#FFFFFF"},
                },
                hovertemplate="%{text}<br>Units Sold: %{x:,}<br>Net Sales: %{y:,.2f}<extra></extra>",
            )
        )
    fig.update_layout(
        title={
            "text": "Top 50 SKUs: Unit Volume vs Net Sales (Colored by Order Count)",
            "x": 0.01,
            "font": {"size": 15, "color": THEME.sidebar_bg, "family": THEME.font_family},
        },
        font={"family": THEME.font_family, "size": 12, "color": THEME.text},
        paper_bgcolor=THEME.card_bg,
        plot_bgcolor=THEME.card_bg,
        height=370,
        margin={"l": 20, "r": 20, "t": 54, "b": 40},
        hoverlabel={"bgcolor": THEME.sidebar_bg, "font": {"color": "#FFFFFF"}},
    )
    fig.update_xaxes(title="Units Sold", gridcolor=THEME.border, tickformat=",.0f")
    fig.update_yaxes(title="Net Sales", gridcolor=THEME.border, tickformat=",.0f")
    return fig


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
    """Render Page 4 — Top/Bottom Products, Quantity Leaders, and SKU Contribution."""
    del full_df, selected_regions, exclude_returns, snapshots, quality_artifacts
    render_page_header(
        title="Product Performance Analysis",
        subtitle="Top 10 vs Bottom 10 SKUs, revenue vs unit volume leaders, and catalog concentration.",
        period_label=period_label,
        source_meta=source_meta,
    )

    if filtered_df.empty:
        render_empty_state()
        return

    kpis = compute_kpis(filtered_df)
    rankings = compute_product_rankings(filtered_df, top_n=10)
    by_sales = rankings["by_sales"].copy()
    by_units = rankings["by_units"].copy()
    bottom_10 = rankings["bottom_by_sales"].copy()

    for frame in (by_sales, by_units, bottom_10):
        if not frame.empty:
            frame["short_label"] = [
                _short_label(pid, pname) for pid, pname in zip(frame["product_id"], frame["product_name"])
            ]

    top_rev = by_sales.iloc[0] if not by_sales.empty else {}
    top_qty = by_units.iloc[0] if not by_units.empty else {}

    render_kpi_row(
        [
            {
                "label": "Active Catalog SKUs",
                "value": format_number(rankings["total_skus"]),
                "sub": f"{format_number(kpis['row_count'])} line items",
                "accent": "navy",
            },
            {
                "label": "Top 10 Revenue Share",
                "value": format_percent(rankings["top_n_sales_share_pct"], 2),
                "sub": "Broad long-tail catalog distribution",
                "accent": "primary",
            },
            {
                "label": "#1 SKU by Revenue",
                "value": str(top_rev.get("product_id", "N/A")),
                "sub": f"{format_number(top_rev.get('total_sales'), 2)} ({format_percent(top_rev.get('sales_share_pct'), 2)})",
                "accent": "secondary",
            },
            {
                "label": "#1 SKU by Units",
                "value": str(top_qty.get("product_id", "N/A")),
                "sub": f"{format_number(top_qty.get('units_sold'))} units sold",
                "accent": "primary",
            },
        ]
    )

    col_a, col_b = st.columns(2, gap="medium")
    with col_a:
        fig_sales = make_horizontal_bar_chart(
            by_sales,
            label_col="short_label",
            value_col="total_sales",
            title="Top 10 Products by Net Sales",
            x_label="Net Sales",
            color=THEME.primary,
            height=390,
            value_format=",.0f",
        )
        st.plotly_chart(fig_sales, use_container_width=True)

    with col_b:
        fig_units = make_horizontal_bar_chart(
            by_units,
            label_col="short_label",
            value_col="units_sold",
            title="Top 10 Products by Units Sold",
            x_label="Units Sold",
            color=THEME.secondary,
            height=390,
            value_format=",.0f",
        )
        st.plotly_chart(fig_units, use_container_width=True)

    col_c, col_d = st.columns(2, gap="medium")
    with col_c:
        fig_bottom = make_horizontal_bar_chart(
            bottom_10,
            label_col="short_label",
            value_col="total_sales",
            title="Bottom 10 Products by Net Sales (incl. Net-Return / Adjustment Codes)",
            x_label="Net Sales",
            color=THEME.accent_danger,
            height=370,
            value_format=",.2f",
        )
        st.plotly_chart(fig_bottom, use_container_width=True)

    with col_d:
        st.plotly_chart(_make_volume_vs_revenue_scatter(rankings["all_products"]), use_container_width=True)

    render_info_banner(
        title="Non-Merchandise Service Codes Note",
        body=(
            "Postage/shipping codes ('DOT' = DOTCOM POSTAGE, 'POST' = POSTAGE) and manual adjustment codes "
            "('M', 'AMAZONFEE', 'CRUK') appear in the product catalog; separate service codes from physical SKUs during merchandising reviews."
        ),
        tone="info",
    )

    search_term = st.text_input("Filter Product Table by ID or Name", value="", placeholder="e.g. 22423 or CAKESTAND")
    tbl = rankings["all_products"][
        ["sales_rank", "units_rank", "product_id", "product_name", "total_orders", "units_sold", "total_sales", "sales_share_pct", "return_lines"]
    ].copy()
    if search_term.strip():
        mask = tbl["product_id"].str.contains(search_term.strip(), case=False, na=False) | tbl["product_name"].str.contains(
            search_term.strip(), case=False, na=False
        )
        tbl = tbl.loc[mask]
    tbl.columns = ["Sales Rank", "Units Rank", "Product ID", "Product Name", "Orders", "Units Sold", "Net Sales", "Share %", "Return Lines"]
    st.dataframe(tbl.head(100), use_container_width=True, hide_index=True)
