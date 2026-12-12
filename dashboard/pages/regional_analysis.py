"""Page 3: Regional & Country Analysis."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from dashboard.calculations import (
    compute_country_performance,
    compute_regional_performance,
)
from dashboard.components import (
    format_number,
    format_percent,
    make_donut_chart,
    make_horizontal_bar_chart,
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
    """Render Page 3 — Regional & Country Revenue Contribution."""
    del full_df, selected_regions, exclude_returns, snapshots, quality_artifacts
    render_page_header(
        title="Regional & Country Analysis",
        subtitle="Geographic sales distribution, regional share %, average order value, and country-level breakdown.",
        period_label=period_label,
        source_meta=source_meta,
    )

    if filtered_df.empty:
        render_empty_state()
        return

    regional_df = compute_regional_performance(filtered_df)
    available_regions = regional_df["region"].tolist()

    focus_region = st.selectbox(
        "Drill Down into Region (for Country Breakdown)",
        options=["All Active Regions"] + available_regions,
        index=0,
        key="regional_page_focus",
    )
    country_regions = None if focus_region == "All Active Regions" else [focus_region]
    country_df = compute_country_performance(filtered_df, regions=country_regions)

    top_reg = regional_df.iloc[0] if not regional_df.empty else {}
    best_aov_row = regional_df.loc[regional_df["avg_order_value"].idxmax()] if not regional_df.empty else {}

    render_kpi_row(
        [
            {
                "label": "Top Region",
                "value": str(top_reg.get("region", "N/A")),
                "sub": f"{format_percent(top_reg.get('region_share_pct'), 2)} share ({format_number(top_reg.get('total_sales'), 2)})",
                "accent": "primary",
            },
            {
                "label": "Highest Regional AOV",
                "value": str(best_aov_row.get("region", "N/A")),
                "sub": f"AOV: {format_number(best_aov_row.get('avg_order_value'), 2)}",
                "accent": "secondary",
            },
            {
                "label": "Active Regions",
                "value": format_number(len(regional_df)),
                "sub": "Macro-regions in selection",
                "accent": "navy",
            },
            {
                "label": "Active Countries",
                "value": format_number(len(country_df)),
                "sub": f"Scope: {focus_region}",
                "accent": "primary",
            },
        ]
    )

    col_left, col_right = st.columns([1.2, 1.0], gap="medium")
    with col_left:
        reg_bar = make_horizontal_bar_chart(
            regional_df,
            label_col="region",
            value_col="total_sales",
            title="Net Sales by Macro-Region",
            x_label="Net Sales",
            color=THEME.primary,
            height=360,
            value_format=",.0f",
        )
        st.plotly_chart(reg_bar, use_container_width=True)

    with col_right:
        donut_df = regional_df.loc[regional_df["total_sales"] > 0].copy()
        # Group micro-regions together for visual clarity when >4 positive regions
        if len(donut_df) > 4:
            major = donut_df.head(3).copy()
            other_val = float(donut_df.iloc[3:]["total_sales"].sum())
            if other_val > 0:
                donut_df = pd.concat(
                    [major[["region", "total_sales"]], pd.DataFrame([{"region": "Other Regions", "total_sales": other_val}])],
                    ignore_index=True,
                )
        share_donut = make_donut_chart(
            donut_df,
            names_col="region",
            values_col="total_sales",
            title="Regional Contribution %",
            height=360,
        )
        st.plotly_chart(share_donut, use_container_width=True)

    top_countries = country_df.head(12).copy()
    ctry_fig = make_horizontal_bar_chart(
        top_countries,
        label_col="country",
        value_col="total_sales",
        title=f"Top Countries by Net Sales ({focus_region})",
        x_label="Net Sales",
        color=THEME.secondary,
        height=390,
        value_format=",.0f",
    )
    st.plotly_chart(ctry_fig, use_container_width=True)

    render_info_banner(
        title="Geographic Granularity Note",
        body=(
            "State, city, and postal code are unavailable (NULL) in the Online Retail dataset; "
            "442 rows marked 'Unspecified' in raw data are mapped cleanly to Region='Unknown' rather than dropped."
        ),
        tone="info",
    )

    tab_reg, tab_ctry = st.tabs(["Regional Comparison Table", "Country Comparison Table"])
    with tab_reg:
        reg_tbl = regional_df[
            ["region_rank", "region", "total_orders", "units_sold", "total_sales", "avg_order_value", "region_share_pct"]
        ].copy()
        reg_tbl.columns = ["Rank", "Region", "Orders", "Units Sold", "Net Sales", "AOV", "Share %"]
        st.dataframe(reg_tbl, use_container_width=True, hide_index=True)

    with tab_ctry:
        ctry_tbl = country_df.copy()
        ctry_tbl.columns = ["Region", "Country", "Orders", "Units Sold", "Net Sales", "AOV", "Scope Share %"]
        st.dataframe(ctry_tbl, use_container_width=True, hide_index=True)
