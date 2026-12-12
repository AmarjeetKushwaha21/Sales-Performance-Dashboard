"""Main entrypoint for the Streamlit Sales Performance Dashboard."""

from __future__ import annotations

import datetime as dt
import html
import importlib
import sys
from pathlib import Path
from typing import Any, Callable

# Ensure repository root is importable when executed via `streamlit run dashboard/app.py`
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from dashboard.calculations import filter_sales_data  # noqa: E402
from dashboard.components import (  # noqa: E402
    inject_custom_css,
    render_info_banner,
    render_page_header,
)
from dashboard.config import NAV_PAGES  # noqa: E402
from dashboard.data_loader import (  # noqa: E402
    DataSourceError,
    SourceMetadata,
    load_quality_artifacts,
    load_sales_dataset,
    load_sql_snapshots,
)


def _reset_filters(min_date: dt.date, max_date: dt.date) -> None:
    """Callback to reset global sidebar filters safely without widget-key mutation errors."""
    st.session_state["filter_date_range"] = (min_date, max_date)
    st.session_state["filter_regions"] = []
    st.session_state["filter_exclude_returns"] = False


def get_page_renderer(page_id: str) -> Callable[..., None] | None:
    """Resolve page render callable from dashboard.pages.<page_id> when available."""
    try:
        mod = importlib.import_module(f"dashboard.pages.{page_id}")
        return getattr(mod, "render", None)
    except ModuleNotFoundError:
        return None


def _render_sidebar(
    sales_df: pd.DataFrame,
    source_meta: SourceMetadata,
) -> tuple[str, dt.date, dt.date, list[str], bool]:
    """Render sidebar navigation, global filters, clear button, and active data source panel."""
    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="sidebar-title">Sales Performance</div>
                <div class="sidebar-subtitle">Online Retail Analytics</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="sidebar-section-label">Navigation</div>', unsafe_allow_html=True)
        labels = [p["label"] for p in NAV_PAGES]
        id_by_label = {p["label"]: p["id"] for p in NAV_PAGES}
        selected_label = st.radio(
            "Navigation",
            options=labels,
            label_visibility="collapsed",
            key="nav_selected_page",
        )
        page_id = id_by_label[selected_label]

        valid_dates = sales_df["order_date"].dropna()
        min_date = valid_dates.min().date() if not valid_dates.empty else dt.date(2010, 12, 1)
        max_date = valid_dates.max().date() if not valid_dates.empty else dt.date(2011, 12, 9)
        regions_all = sorted(
            [str(r) for r in sales_df["region"].dropna().unique() if str(r).strip()]
        )

        if "filter_date_range" not in st.session_state:
            st.session_state["filter_date_range"] = (min_date, max_date)
        if "filter_regions" not in st.session_state:
            st.session_state["filter_regions"] = []
        if "filter_exclude_returns" not in st.session_state:
            st.session_state["filter_exclude_returns"] = False

        st.markdown('<div class="sidebar-section-label">Global Filters</div>', unsafe_allow_html=True)
        date_val = st.date_input(
            "Date Range",
            min_value=min_date,
            max_value=max_date,
            key="filter_date_range",
        )
        if isinstance(date_val, tuple) and len(date_val) == 2:
            start_date, end_date = date_val[0], date_val[1]
        elif isinstance(date_val, tuple) and len(date_val) == 1:
            start_date = end_date = date_val[0]
        else:
            start_date = end_date = date_val if isinstance(date_val, dt.date) else min_date

        selected_regions = st.multiselect(
            "Region (All if empty)",
            options=regions_all,
            key="filter_regions",
        )
        exclude_returns = st.checkbox(
            "Exclude Return / Credit Lines",
            key="filter_exclude_returns",
        )
        st.button(
            "Clear Filters",
            on_click=_reset_filters,
            args=(min_date, max_date),
            use_container_width=True,
        )

        st.markdown('<div class="sidebar-section-label">Active Data Source</div>', unsafe_allow_html=True)
        fallback_note = (
            f"<div style='color:#D7E2F0; margin-top:0.25rem;'>{html.escape(source_meta.fallback_reason)}</div>"
            if source_meta.fallback_reason
            else ""
        )
        st.markdown(
            f"""
            <div class="sidebar-source-box">
                <div><strong>Mode:</strong> {html.escape(source_meta.source_mode)}</div>
                <div><strong>Source:</strong> {html.escape(source_meta.detail_source)}</div>
                <div><strong>Loaded Rows:</strong> {len(sales_df):,}</div>
                {fallback_note}
            </div>
            """,
            unsafe_allow_html=True,
        )

    return page_id, start_date, end_date, selected_regions, exclude_returns


def main() -> None:
    """Run the Streamlit Sales Performance Dashboard application."""
    st.set_page_config(
        page_title="Sales Performance Dashboard",
        page_icon=":bar_chart:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()

    try:
        sales_df, source_meta = load_sales_dataset(prefer_oracle=True)
        snapshots = load_sql_snapshots()
        quality_artifacts: dict[str, Any] = load_quality_artifacts()
    except DataSourceError as exc:
        st.error(f"Data source unavailable: {exc}")
        st.info(
            "Verify one of the configured sources: (1) Oracle Docker with `.env`, "
            "(2) `SALES_PARQUET_URL` in environment or Streamlit Secrets, or "
            "(3) local `data/processed/sales_clean.parquet` / `data/processed/sales_clean.csv`."
        )
        st.stop()
        return

    page_id, start_date, end_date, selected_regions, exclude_returns = _render_sidebar(
        sales_df=sales_df,
        source_meta=source_meta,
    )

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    filtered_df = filter_sales_data(
        sales_df,
        start_date=start_date,
        end_date=end_date,
        regions=selected_regions,
        exclude_returns=exclude_returns,
    )
    period_label = f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"

    renderer = get_page_renderer(page_id)
    if renderer is not None:
        renderer(
            filtered_df=filtered_df,
            full_df=sales_df,
            source_meta=source_meta,
            period_label=period_label,
            selected_regions=selected_regions,
            exclude_returns=exclude_returns,
            snapshots=snapshots,
            quality_artifacts=quality_artifacts,
        )
    else:
        page_meta = next((p for p in NAV_PAGES if p["id"] == page_id), {"label": page_id})
        render_page_header(
            title=page_meta["label"],
            subtitle="Stage 3 application shell active — page module will be attached in Stage 4.",
            period_label=period_label,
            source_meta=source_meta,
        )
        render_info_banner(
            title="Stage 3 UI Shell Ready",
            body=(
                f"Active filter selection matches {len(filtered_df):,} of {len(sales_df):,} validated order lines. "
                "Individual page visualizations are scheduled for Stage 4."
            ),
            tone="info",
        )


if __name__ == "__main__" or (
    st is not None and getattr(getattr(st, "runtime", None), "exists", lambda: False)()
):
    main()
