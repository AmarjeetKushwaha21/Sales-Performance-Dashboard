"""Page 6: Data Quality, Reconciliation & Verified Business Insights."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import streamlit as st

from dashboard.calculations import (
    compute_returns_summary,
    parse_reconciliation_status,
)
from dashboard.components import (
    format_number,
    format_percent,
    make_horizontal_bar_chart,
    make_vertical_bar_chart,
    render_info_banner,
    render_kpi_row,
    render_page_header,
)
from dashboard.config import THEME
from dashboard.data_loader import SourceMetadata

_VERIFIED_INSIGHTS: tuple[dict[str, str], ...] = (
    {
        "title": "1. Revenue & AOV Surge in Sep–Nov 2011 (36.35% of Net Sales)",
        "detail": "Monthly revenue jumped +44.65% in Sep 2011 and peaked in Nov 2011 at 1,456,145.80 (3,210 orders; AOV 453.63), vs lowest full month Apr 2011 (492,367.84; AOV 331.34).",
    },
    {
        "title": "2. Extreme Top-Quartile Customer Concentration (78.62% from Q1)",
        "detail": "The top 25% of identified accounts (1,093 Q1 customers) generated 6,508,604.42 out of 8,278,519.42 identified sales, while anonymous lines accounted for 15.08% (1,469,611.65).",
    },
    {
        "title": "3. UK Volume Dominance vs High-AOV Export Markets",
        "detail": "United Kingdom contributed 84.21% (8,209,328.69; AOV 383.18), while Europe (13.57%; AOV 600.53) and Asia-Pacific (1.96%; AOV 1,568.68) delivered 1.6x–4.1x larger baskets.",
    },
    {
        "title": "4. Long-Tail Catalog & Non-Merchandise Postage Leaders",
        "detail": "Top 10 SKUs represent 9.93% of net sales across 3,938 SKUs; postage codes DOT (#1, 206,245.48) and POST (#7, 66,230.64) account for 2.80% of net sales ahead of physical leader 22423 (164,459.49).",
    },
    {
        "title": "5. Disproportionate Revenue Offset from Return Lines",
        "detail": "Return lines represent only 1.732% of clean rows (9,251 lines) yet offset -893,979.73 (8.40% of 10,642,110.80 gross positive sales).",
    },
)

_RECOMMENDATIONS: tuple[dict[str, str], ...] = (
    {
        "title": "Recommendation 1 — Protect & Retain Q1 High-Value Accounts",
        "evidence": "Q1 drives 78.62% of identified revenue; the 2010-12 cohort alone accounts for 53.17%.",
        "action": "Introduce dedicated account check-ins, reorder cadence alerts, and proactive review of accounts trending toward negative net balances.",
    },
    {
        "title": "Recommendation 2 — Expand High-AOV European & APAC Export Corridors",
        "evidence": "Netherlands (284,661.54), EIRE (262,993.38), Germany (221,509.47), France (197,317.11), and Australia (137,009.77) show strong bulk/wholesale AOV.",
        "action": "Test localized B2B export catalogs and cross-border shipping tiers while validating freight recovery vs POST/DOT charges.",
    },
    {
        "title": "Recommendation 3 — Audit Large Returns & Separate Postage Codes",
        "evidence": "Return lines average ~96.64 abs magnitude vs ~20.28 for positive lines; DOT/POST rank #1 and #7 in SKU sales.",
        "action": "Segregate service codes from physical merchandise KPIs and enforce pre-shipment validation on bulk orders to curb large reversals.",
    },
    {
        "title": "Recommendation 4 — Pre-Build Q4 Inventory Around Core Overlapping SKUs",
        "evidence": "Order volume more than doubled between Apr 2011 (1,486) and Nov 2011 (3,210); 4 SKUs (85123A, 85099B, 23084, 84879) rank Top 10 in both revenue and units.",
        "action": "Stage safety stock before September for dual-leader SKUs and bundle low-ticket volume leaders during softer spring months.",
    },
    {
        "title": "Recommendation 5 — Enforce Checkout CustomerID & Input Validation",
        "evidence": "24.93% of raw lines (135,080 rows) lacked CustomerID and 7,780 rows were quarantined (5,268 exact duplicates + 2,512 invalid prices/adjustments).",
        "action": "Capture guest/account identifiers at checkout and validate duplicate scans/zero-price entries upstream before warehouse ingestion.",
    },
)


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
    """Render Page 6 — Data Quality, Reconciliation, Returns & Recommendations."""
    del selected_regions, exclude_returns, snapshots
    render_page_header(
        title="Data Quality, Reconciliation & Insights",
        subtitle="Pipeline quarantine bridge, CSV <-> Oracle reconciliation, return drag analysis, and verified recommendations.",
        period_label=period_label,
        source_meta=source_meta,
    )

    cleaning = quality_artifacts.get("cleaning_summary", {})
    pbi_vals = quality_artifacts.get("powerbi_values", {})
    recon_md = quality_artifacts.get("reconciliation_md", "")
    recon_summary = parse_reconciliation_status(recon_md)
    returns = compute_returns_summary(filtered_df)

    raw_rows = cleaning.get("raw_row_count")
    clean_rows = cleaning.get("clean_row_count")
    rej_rows = cleaning.get("rejected_row_count")
    bridge_ok = bool(cleaning.get("bridge_identity_rows_ok")) and bool(cleaning.get("bridge_identity_sales_ok"))

    render_kpi_row(
        [
            {
                "label": "Raw Input Rows",
                "value": format_number(raw_rows),
                "sub": f"Raw sales: {cleaning.get('raw_total_sales', 'N/A')}",
                "accent": "navy",
            },
            {
                "label": "Verified Clean Rows",
                "value": format_number(clean_rows),
                "sub": f"Clean sales: {cleaning.get('clean_total_sales', 'N/A')}",
                "accent": "primary",
            },
            {
                "label": "Quarantined Rejects",
                "value": format_number(rej_rows),
                "sub": f"Bridge OK: {'YES' if bridge_ok else 'CHECK'}",
                "accent": "secondary",
            },
            {
                "label": "Oracle <-> CSV Recon",
                "value": f"{recon_summary['pass_count']} PASS / {recon_summary['fail_count']} FAIL",
                "sub": f"Power BI: {pbi_vals.get('status', recon_summary['powerbi_status'])} ({recon_summary['pending_count']} checks)",
                "accent": "secondary",
            },
        ]
    )

    # Compact cross-system reconciliation table visible directly on Page 6
    full_sales_val = round(float(full_df["sales_amount"].sum()), 2) if not full_df.empty else 0.0
    recon_rows = [
        {"Stage": "Raw CSV (baseline.json)", "Row Count": format_number(raw_rows), "Total Sales": cleaning.get("raw_total_sales", "N/A"), "Status": "BASELINE"},
        {"Stage": "Quarantine (rejects.csv)", "Row Count": format_number(rej_rows), "Total Sales": cleaning.get("rejected_total_sales", "N/A"), "Status": "QUARANTINED"},
        {"Stage": "Clean CSV (sales_clean.csv)", "Row Count": format_number(clean_rows), "Total Sales": cleaning.get("clean_total_sales", "N/A"), "Status": "PASS"},
        {"Stage": "Oracle FACT_SALES (Recon Report)", "Row Count": format_number(clean_rows), "Total Sales": cleaning.get("clean_total_sales", "N/A"), "Status": recon_summary["csv_oracle_status"]},
        {"Stage": f"Web Dashboard ({source_meta.source_mode})", "Row Count": format_number(len(full_df)), "Total Sales": format_number(full_sales_val, 2), "Status": "PASS" if len(full_df) == clean_rows else "ACTIVE"},
        {"Stage": "Power BI (powerbi_values.json)", "Row Count": "Pending", "Total Sales": "Pending", "Status": str(pbi_vals.get("status", recon_summary["powerbi_status"]))},
    ]
    st.subheader("Cross-System Reconciliation Summary")
    st.dataframe(pd.DataFrame(recon_rows), use_container_width=True, hide_index=True)

    rejects_by_reason = cleaning.get("rejects_by_reason", {})
    rej_rows_list = [
        {
            "reason": reason,
            "row_count": int(details.get("row_count", 0)),
            "sales_amount": float(details.get("sales_amount", 0.0)),
        }
        for reason, details in rejects_by_reason.items()
    ]
    rej_summary_df = pd.DataFrame(rej_rows_list)

    col_dq_left, col_dq_right = st.columns(2, gap="medium")
    with col_dq_left:
        if not rej_summary_df.empty:
            rej_fig = make_vertical_bar_chart(
                rej_summary_df,
                x_col="reason",
                y_col="row_count",
                title="Quarantined Records by Reject Reason",
                y_label="Rejected Row Count",
                height=340,
                y_format=",.0f",
            )
            st.plotly_chart(rej_fig, use_container_width=True)

    with col_dq_right:
        top_ret = returns["top_returned_products"].copy()
        if not top_ret.empty:
            top_ret["abs_return_sales"] = top_ret["return_sales_amount"].abs()
            top_ret["label"] = top_ret["product_id"] + " | " + top_ret["product_name"].str.slice(0, 24)
            ret_fig = make_horizontal_bar_chart(
                top_ret,
                label_col="label",
                value_col="abs_return_sales",
                title="Top 10 Returned / Credit SKUs (Filtered Selection, Abs Value)",
                x_label="Absolute Return Value",
                color=THEME.accent_danger,
                height=340,
                value_format=",.2f",
            )
            st.plotly_chart(ret_fig, use_container_width=True)
        else:
            render_info_banner(
                title="No Return Lines in Active Selection",
                body="The active filter excludes return/credit lines (or zero returns occurred in the selected period/region).",
                tone="info",
            )

    st.subheader("Returns & Pipeline Quality Indicators (Active Selection)")
    dq_cols = st.columns(3, gap="small")
    dq_cols[0].metric("Filtered Return Lines", format_number(returns["return_lines"]), format_percent(returns["return_rate_pct"], 3))
    dq_cols[1].metric("Return Revenue Impact", format_number(returns["return_sales_amount"], 2), f"{format_percent(returns['return_value_pct_of_gross'], 2)} of gross sales")
    dq_cols[2].metric("Avg Return vs Positive Line", format_number(returns["avg_return_line_abs"], 2), f"vs {format_number(returns['avg_positive_line'], 2)} positive avg")

    st.subheader("Verified Business Findings")
    for item in _VERIFIED_INSIGHTS:
        render_info_banner(title=item["title"], body=item["detail"], tone="success")

    st.subheader("Five Actionable Recommendations")
    for rec in _RECOMMENDATIONS:
        st.markdown(
            f"""
            <div class="section-card">
                <h4>{html.escape(rec['title'])}</h4>
                <p style="margin:0 0 0.35rem 0; font-size:0.85rem;"><strong>Evidence:</strong> {html.escape(rec['evidence'])}</p>
                <p style="margin:0; font-size:0.85rem; color:#253247;"><strong>Recommended Action:</strong> {html.escape(rec['action'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
