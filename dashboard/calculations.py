"""Pure, deterministic business metric calculations matching docs/kpi_definitions.md."""

from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import numpy as np
import pandas as pd

from dashboard.config import (
    PLACEHOLDER_CATEGORIES,
    PLACEHOLDER_SUBCATEGORIES,
    UNKNOWN_CUSTOMER_ID,
)


def _round_money(value: float | int | Decimal) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def filter_sales_data(
    df: pd.DataFrame,
    start_date: dt.date | pd.Timestamp | None = None,
    end_date: dt.date | pd.Timestamp | None = None,
    regions: list[str] | tuple[str, ...] | None = None,
    exclude_returns: bool = False,
) -> pd.DataFrame:
    """Filter order-line records cleanly without redundant copies when unfiltered."""
    if df.empty:
        return df

    has_filter = False
    mask = pd.Series(True, index=df.index)
    if start_date is not None:
        start_ts = pd.Timestamp(start_date).normalize()
        start_mask = df["order_date"] >= start_ts
        if not bool(start_mask.all()):
            mask &= start_mask
            has_filter = True
    if end_date is not None:
        end_ts = pd.Timestamp(end_date).normalize() + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
        end_mask = df["order_date"] <= end_ts
        if not bool(end_mask.all()):
            mask &= end_mask
            has_filter = True
    if regions:
        mask &= df["region"].isin(list(regions))
        has_filter = True
    if exclude_returns:
        mask &= df["is_return_flag"] == 0
        has_filter = True

    return df.loc[mask] if has_filter else df


def compute_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Compute core executive KPIs dynamically per docs/kpi_definitions.md (no profit assumed)."""
    if df.empty:
        return {
            "row_count": 0,
            "total_sales": 0.0,
            "total_orders": 0,
            "units_sold": 0,
            "avg_order_value": None,
            "unique_customers": 0,
            "return_lines": 0,
            "return_rate_pct": 0.0,
            "return_sales_amount": 0.0,
            "positive_gross_sales": 0.0,
            "return_value_pct_of_gross": 0.0,
            "min_order_date": None,
            "max_order_date": None,
        }

    row_count = int(len(df))
    total_sales = _round_money(df["sales_amount"].sum())
    order_ids = df["order_id"].replace("", pd.NA).dropna()
    total_orders = int(order_ids.nunique())
    units_sold = int(round(float(df["quantity"].fillna(0).sum())))
    avg_order_value = _round_money(total_sales / total_orders) if total_orders > 0 else None

    known_customers = df.loc[
        df["customer_id"].notna()
        & (df["customer_id"] != "")
        & (df["customer_id"] != UNKNOWN_CUSTOMER_ID),
        "customer_id",
    ]
    unique_customers = int(known_customers.nunique())

    is_ret = df["is_return_flag"].fillna(0).astype(int) == 1
    return_lines = int(is_ret.sum())
    return_rate_pct = round((return_lines / row_count) * 100.0, 3) if row_count > 0 else 0.0
    return_sales_amount = _round_money(df.loc[is_ret, "sales_amount"].sum())
    positive_gross_sales = _round_money(df.loc[~is_ret, "sales_amount"].sum())
    return_value_pct_of_gross = (
        round((abs(return_sales_amount) / positive_gross_sales) * 100.0, 2)
        if positive_gross_sales > 0
        else 0.0
    )

    valid_dates = df["order_date"].dropna()
    min_date = valid_dates.min().strftime("%Y-%m-%d") if not valid_dates.empty else None
    max_date = valid_dates.max().strftime("%Y-%m-%d") if not valid_dates.empty else None

    return {
        "row_count": row_count,
        "total_sales": total_sales,
        "total_orders": total_orders,
        "units_sold": units_sold,
        "avg_order_value": avg_order_value,
        "unique_customers": unique_customers,
        "return_lines": return_lines,
        "return_rate_pct": return_rate_pct,
        "return_sales_amount": return_sales_amount,
        "positive_gross_sales": positive_gross_sales,
        "return_value_pct_of_gross": return_value_pct_of_gross,
        "min_order_date": min_date,
        "max_order_date": max_date,
    }


def compute_monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly revenue, orders, units, MoM %, cumulative total, and 3M moving average."""
    columns = [
        "year",
        "month",
        "year_month",
        "line_count",
        "total_orders",
        "units_sold",
        "total_sales",
        "avg_order_value",
        "prev_month_sales",
        "mom_growth_pct",
        "running_total_sales",
        "moving_avg_3m_sales",
        "observed_days",
        "is_partial_month",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    work = df[["year", "month", "year_month", "order_id", "quantity", "sales_amount"]].assign(
        order_day=df["order_date"].dt.date
    )
    monthly = (
        work.groupby(["year", "month", "year_month"], as_index=False, observed=True)
        .agg(
            line_count=("order_id", "count"),
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
            observed_days=("order_day", "nunique"),
        )
        .sort_values(["year", "month"], ascending=[True, True])
        .reset_index(drop=True)
    )
    monthly["total_sales"] = monthly["total_sales"].round(2)
    monthly["units_sold"] = monthly["units_sold"].round(0).astype(int)
    monthly["avg_order_value"] = np.where(
        monthly["total_orders"] > 0,
        (monthly["total_sales"] / monthly["total_orders"]).round(2),
        np.nan,
    )
    monthly["prev_month_sales"] = monthly["total_sales"].shift(1)
    monthly["mom_growth_pct"] = np.where(
        monthly["prev_month_sales"].notna() & (monthly["prev_month_sales"] != 0),
        ((monthly["total_sales"] - monthly["prev_month_sales"]) / monthly["prev_month_sales"].abs()) * 100.0,
        np.nan,
    )
    monthly["mom_growth_pct"] = monthly["mom_growth_pct"].round(4)
    monthly["running_total_sales"] = monthly["total_sales"].cumsum().round(2)
    monthly["moving_avg_3m_sales"] = monthly["total_sales"].rolling(window=3, min_periods=1).mean().round(2)
    monthly["is_partial_month"] = monthly["observed_days"] < 15
    return monthly


def get_peak_and_lowest_months(monthly_df: pd.DataFrame) -> dict[str, Any]:
    """Identify peak and lowest revenue months, separating partial-month truncation."""
    if monthly_df.empty:
        return {"peak": None, "lowest_overall": None, "lowest_full": None}

    peak_row = monthly_df.loc[monthly_df["total_sales"].idxmax()].to_dict()
    low_overall = monthly_df.loc[monthly_df["total_sales"].idxmin()].to_dict()
    full_months = monthly_df.loc[~monthly_df["is_partial_month"]]
    low_full = (
        full_months.loc[full_months["total_sales"].idxmin()].to_dict()
        if not full_months.empty
        else low_overall
    )
    return {"peak": peak_row, "lowest_overall": low_overall, "lowest_full": low_full}


def compute_regional_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Compute regional net sales, orders, units, AOV, share %, and rank."""
    columns = [
        "region",
        "line_count",
        "total_orders",
        "units_sold",
        "total_sales",
        "avg_order_value",
        "region_share_pct",
        "region_rank",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    reg = (
        df.groupby("region", as_index=False, observed=True)
        .agg(
            line_count=("order_id", "count"),
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
        )
        .sort_values(["total_sales", "region"], ascending=[False, True])
        .reset_index(drop=True)
    )
    reg["total_sales"] = reg["total_sales"].round(2)
    reg["units_sold"] = reg["units_sold"].round(0).astype(int)
    reg["avg_order_value"] = np.where(
        reg["total_orders"] > 0, (reg["total_sales"] / reg["total_orders"]).round(2), np.nan
    )
    grand_total = reg["total_sales"].sum()
    reg["region_share_pct"] = (
        ((reg["total_sales"] / grand_total) * 100.0).round(4) if grand_total != 0 else 0.0
    )
    reg["region_rank"] = reg["total_sales"].rank(ascending=False, method="min").astype(int)
    return reg


def compute_country_performance(df: pd.DataFrame, regions: list[str] | None = None) -> pd.DataFrame:
    """Compute country-level breakdown within selected regions."""
    columns = ["region", "country", "total_orders", "units_sold", "total_sales", "avg_order_value", "country_share_pct"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    subset = df if not regions else df.loc[df["region"].isin(regions)]
    if subset.empty:
        return pd.DataFrame(columns=columns)

    ctry = (
        subset.groupby(["region", "country"], as_index=False, observed=True)
        .agg(
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
        )
        .sort_values(["total_sales", "country"], ascending=[False, True])
        .reset_index(drop=True)
    )
    ctry["total_sales"] = ctry["total_sales"].round(2)
    ctry["units_sold"] = ctry["units_sold"].round(0).astype(int)
    ctry["avg_order_value"] = np.where(
        ctry["total_orders"] > 0, (ctry["total_sales"] / ctry["total_orders"]).round(2), np.nan
    )
    grand_total = ctry["total_sales"].sum()
    ctry["country_share_pct"] = (
        ((ctry["total_sales"] / grand_total) * 100.0).round(4) if grand_total != 0 else 0.0
    )
    return ctry


def compute_product_rankings(df: pd.DataFrame, top_n: int = 10) -> dict[str, Any]:
    """Compute Top-N, Bottom-N, and full product rankings aligned with VW_TOP_PRODUCTS."""
    empty_cols = [
        "product_id",
        "product_name",
        "category",
        "line_count",
        "total_orders",
        "units_sold",
        "total_sales",
        "return_lines",
        "sales_share_pct",
        "sales_rank",
        "units_rank",
    ]
    if df.empty:
        empty_df = pd.DataFrame(columns=empty_cols)
        return {
            "all_products": empty_df,
            "by_sales": empty_df,
            "by_units": empty_df,
            "bottom_by_sales": empty_df,
            "top_n_sales_share_pct": 0.0,
            "total_skus": 0,
        }

    # Aggregate by product_id (picking deterministic first/max name & category just like DIM_PRODUCT)
    grouped = (
        df.groupby("product_id", as_index=False)
        .agg(
            product_name=("product_name", "first"),
            category=("category", "first"),
            line_count=("order_id", "count"),
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
            return_lines=("is_return_flag", "sum"),
        )
    )
    grouped["total_sales"] = grouped["total_sales"].round(2)
    grouped["units_sold"] = grouped["units_sold"].round(0).astype(int)
    grouped["return_lines"] = grouped["return_lines"].astype(int)

    total_net = grouped["total_sales"].sum()
    grouped["sales_share_pct"] = (
        ((grouped["total_sales"] / total_net) * 100.0).round(4) if total_net != 0 else 0.0
    )
    grouped["sales_rank"] = grouped["total_sales"].rank(ascending=False, method="min").astype(int)
    grouped["units_rank"] = grouped["units_sold"].rank(ascending=False, method="min").astype(int)

    by_sales = (
        grouped.sort_values(["total_sales", "product_id"], ascending=[False, True])
        .head(top_n)
        .reset_index(drop=True)
    )
    by_units = (
        grouped.sort_values(["units_sold", "product_id"], ascending=[False, True])
        .head(top_n)
        .reset_index(drop=True)
    )
    bottom_by_sales = (
        grouped.sort_values(["total_sales", "product_id"], ascending=[True, True])
        .head(top_n)
        .reset_index(drop=True)
    )
    top_n_share = round(float(by_sales["sales_share_pct"].sum()), 2) if not by_sales.empty else 0.0

    return {
        "all_products": grouped.sort_values(["sales_rank", "product_id"]).reset_index(drop=True),
        "by_sales": by_sales,
        "by_units": by_units,
        "bottom_by_sales": bottom_by_sales,
        "top_n_sales_share_pct": top_n_share,
        "total_skus": int(len(grouped)),
    }


def compute_sales_composition(df: pd.DataFrame) -> dict[str, Any]:
    """Compute real gross-vs-return composition and detect single-placeholder category values."""
    if df.empty:
        return {
            "is_placeholder_category": True,
            "categories": [],
            "sub_categories": [],
            "composition_df": pd.DataFrame(columns=["component", "line_count", "sales_amount"]),
        }

    unique_cats = sorted(set(df["category"].dropna()) - {""})
    unique_subcats = sorted(set(df["sub_category"].dropna()) - {""})
    is_placeholder = (
        set(unique_cats).issubset(PLACEHOLDER_CATEGORIES)
        and set(unique_subcats).issubset(PLACEHOLDER_SUBCATEGORIES)
    )

    is_ret = df["is_return_flag"].fillna(0).astype(int) == 1
    pos_sales = _round_money(df.loc[~is_ret, "sales_amount"].sum())
    ret_abs = _round_money(abs(df.loc[is_ret, "sales_amount"].sum()))
    comp_rows = [
        {"component": "Positive Order Lines", "line_count": int((~is_ret).sum()), "sales_amount": pos_sales},
        {"component": "Return / Credit Lines (Abs)", "line_count": int(is_ret.sum()), "sales_amount": ret_abs},
    ]
    return {
        "is_placeholder_category": is_placeholder,
        "categories": unique_cats,
        "sub_categories": unique_subcats,
        "composition_df": pd.DataFrame(comp_rows),
    }


def compute_customer_analysis(
    df: pd.DataFrame,
    quartiles_snapshot: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Compute identified vs anonymous sales, customer quartiles, and cohort summaries."""
    empty_split = pd.DataFrame(
        columns=["customer_type", "line_count", "customer_count", "total_orders", "units_sold", "total_sales", "sales_share_pct"]
    )
    empty_quartiles = pd.DataFrame(
        columns=["spend_quartile", "customer_count", "total_orders", "units_sold", "min_customer_sales", "max_customer_sales", "avg_customer_sales", "quartile_total_sales", "share_of_identified_pct"]
    )
    empty_cohorts = pd.DataFrame(
        columns=["cohort_month", "cohort_customers", "total_orders", "units_sold", "total_sales"]
    )
    if df.empty:
        return {
            "unique_customers": 0,
            "split_df": empty_split,
            "quartiles_df": empty_quartiles,
            "cohorts_df": empty_cohorts,
            "top_customers": pd.DataFrame(),
            "anonymous_line_pct": 0.0,
            "anonymous_sales_pct": 0.0,
        }

    work = df[["customer_id", "order_id", "quantity", "sales_amount", "order_date"]].assign(
        customer_type=np.where(
            df["customer_id"] == UNKNOWN_CUSTOMER_ID, "Anonymous (Missing CustomerID)", "Identified"
        )
    )
    split_df = (
        work.groupby("customer_type", as_index=False)
        .agg(
            line_count=("order_id", "count"),
            customer_count=("customer_id", "nunique"),
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
        )
        .sort_values("total_sales", ascending=False)
        .reset_index(drop=True)
    )
    split_df["total_sales"] = split_df["total_sales"].round(2)
    split_df["units_sold"] = split_df["units_sold"].round(0).astype(int)
    # Anonymous bucket represents 1 placeholder ID rather than individual known accounts
    split_df.loc[split_df["customer_type"].str.startswith("Anonymous"), "customer_count"] = 0
    total_net = split_df["total_sales"].sum()
    split_df["sales_share_pct"] = (
        ((split_df["total_sales"] / total_net) * 100.0).round(2) if total_net != 0 else 0.0
    )

    anon_row = split_df.loc[split_df["customer_type"].str.startswith("Anonymous")]
    anon_line_pct = round(float(anon_row["line_count"].sum()) / len(df) * 100.0, 2) if len(df) else 0.0
    anon_sales_pct = round(float(anon_row["sales_share_pct"].sum()), 2) if not anon_row.empty else 0.0

    identified = work.loc[work["customer_id"] != UNKNOWN_CUSTOMER_ID].copy()
    if identified.empty:
        return {
            "unique_customers": 0,
            "split_df": split_df,
            "quartiles_df": empty_quartiles,
            "cohorts_df": empty_cohorts,
            "top_customers": pd.DataFrame(),
            "anonymous_line_pct": anon_line_pct,
            "anonymous_sales_pct": anon_sales_pct,
        }

    cust_agg = (
        identified.groupby("customer_id", as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
            first_order_date=("order_date", "min"),
        )
        .sort_values(["total_sales", "customer_id"], ascending=[False, True])
        .reset_index(drop=True)
    )
    cust_agg["total_sales"] = cust_agg["total_sales"].round(2)
    cust_agg["units_sold"] = cust_agg["units_sold"].round(0).astype(int)

    # Dynamic NTILE(4) equivalent matching Oracle VW_CUSTOMER_SEGMENTS
    n_cust = len(cust_agg)
    if n_cust >= 4:
        # Rank descending by total_sales and partition into 4 balanced quartiles (1 = highest spend)
        cust_agg["spend_quartile"] = (np.arange(n_cust) * 4) // n_cust + 1
        quartiles_df = (
            cust_agg.groupby("spend_quartile", as_index=False)
            .agg(
                customer_count=("customer_id", "count"),
                total_orders=("total_orders", "sum"),
                units_sold=("units_sold", "sum"),
                min_customer_sales=("total_sales", "min"),
                max_customer_sales=("total_sales", "max"),
                avg_customer_sales=("total_sales", "mean"),
                quartile_total_sales=("total_sales", "sum"),
            )
            .sort_values("spend_quartile")
            .reset_index(drop=True)
        )
        for col in ("min_customer_sales", "max_customer_sales", "avg_customer_sales", "quartile_total_sales"):
            quartiles_df[col] = quartiles_df[col].round(2)
        ident_total = quartiles_df["quartile_total_sales"].sum()
        quartiles_df["share_of_identified_pct"] = (
            ((quartiles_df["quartile_total_sales"] / ident_total) * 100.0).round(2)
            if ident_total != 0
            else 0.0
        )
    elif quartiles_snapshot is not None and not quartiles_snapshot.empty:
        cust_agg["spend_quartile"] = pd.NA
        quartiles_df = quartiles_snapshot.copy()
    else:
        cust_agg["spend_quartile"] = pd.NA
        quartiles_df = empty_quartiles

    cust_cohort_map = cust_agg[["customer_id", "first_order_date"]].copy()
    cust_cohort_map["cohort_month"] = cust_cohort_map["first_order_date"].dt.strftime("%Y-%m")
    ident_with_cohort = identified.merge(cust_cohort_map[["customer_id", "cohort_month"]], on="customer_id", how="left")
    cohorts_df = (
        ident_with_cohort.groupby("cohort_month", as_index=False)
        .agg(
            cohort_customers=("customer_id", "nunique"),
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
        )
        .sort_values("cohort_month")
        .reset_index(drop=True)
    )
    cohorts_df["total_sales"] = cohorts_df["total_sales"].round(2)
    cohorts_df["units_sold"] = cohorts_df["units_sold"].round(0).astype(int)

    return {
        "unique_customers": int(n_cust),
        "split_df": split_df,
        "quartiles_df": quartiles_df,
        "cohorts_df": cohorts_df,
        "top_customers": cust_agg.head(15).copy(),
        "anonymous_line_pct": anon_line_pct,
        "anonymous_sales_pct": anon_sales_pct,
    }


def compute_returns_summary(df: pd.DataFrame) -> dict[str, Any]:
    """Summarize return/cancellation lines and top returned SKUs."""
    if df.empty:
        return {
            "return_lines": 0,
            "return_rate_pct": 0.0,
            "return_sales_amount": 0.0,
            "positive_gross_sales": 0.0,
            "return_value_pct_of_gross": 0.0,
            "avg_return_line_abs": 0.0,
            "avg_positive_line": 0.0,
            "top_returned_products": pd.DataFrame(),
        }

    is_ret = df["is_return_flag"].fillna(0).astype(int) == 1
    ret_df = df.loc[is_ret]
    pos_df = df.loc[~is_ret]
    return_lines = int(len(ret_df))
    return_rate_pct = round((return_lines / len(df)) * 100.0, 3) if len(df) else 0.0
    return_sales_amount = _round_money(ret_df["sales_amount"].sum())
    positive_gross_sales = _round_money(pos_df["sales_amount"].sum())
    return_value_pct = (
        round((abs(return_sales_amount) / positive_gross_sales) * 100.0, 2)
        if positive_gross_sales > 0
        else 0.0
    )
    avg_ret_abs = _round_money(abs(return_sales_amount) / return_lines) if return_lines > 0 else 0.0
    avg_pos = _round_money(positive_gross_sales / len(pos_df)) if len(pos_df) > 0 else 0.0

    top_ret = pd.DataFrame()
    if not ret_df.empty:
        top_ret = (
            ret_df.groupby("product_id", as_index=False)
            .agg(
                product_name=("product_name", "first"),
                return_lines=("order_id", "count"),
                return_units=("quantity", "sum"),
                return_sales_amount=("sales_amount", "sum"),
            )
            .sort_values("return_sales_amount", ascending=True)
            .head(10)
            .reset_index(drop=True)
        )
        top_ret["return_sales_amount"] = top_ret["return_sales_amount"].round(2)

    return {
        "return_lines": return_lines,
        "return_rate_pct": return_rate_pct,
        "return_sales_amount": return_sales_amount,
        "positive_gross_sales": positive_gross_sales,
        "return_value_pct_of_gross": return_value_pct,
        "avg_return_line_abs": avg_ret_abs,
        "avg_positive_line": avg_pos,
        "top_returned_products": top_ret,
    }


def parse_reconciliation_status(recon_md: str) -> dict[str, Any]:
    """Extract PASS/FAIL/PENDING counts and stage summary from reconciliation_report.md."""
    summary = {"pass_count": 0, "fail_count": 0, "pending_count": 0, "total_checks": 0, "csv_oracle_status": "UNKNOWN", "powerbi_status": "PENDING"}
    if not recon_md:
        return summary

    cleaned = recon_md.replace("`", "")
    counts_match = re.search(
        r"PASS\s*=\s*(\d+),\s*FAIL\s*=\s*(\d+),\s*PENDING\s*=\s*(\d+)\s*\(Total\s*=\s*(\d+)\)",
        cleaned,
    )
    if counts_match:
        summary["pass_count"] = int(counts_match.group(1))
        summary["fail_count"] = int(counts_match.group(2))
        summary["pending_count"] = int(counts_match.group(3))
        summary["total_checks"] = int(counts_match.group(4))

    csv_oracle = re.search(r"CSV <-> Oracle Status\*\*:\s*\*\*([A-Z]+)\*\*", cleaned)
    if csv_oracle:
        summary["csv_oracle_status"] = csv_oracle.group(1)

    pbi = re.search(r"Power BI Status\*\*:\s*\*\*([A-Z]+)\*\*", cleaned)
    if pbi:
        summary["powerbi_status"] = pbi.group(1)

    return summary
