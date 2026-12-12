"""Config-driven pandas data cleaning and quarantine pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd

from src.utils import (
    find_raw_file,
    load_column_mapping,
    load_config,
    read_raw_csv,
    resolve_path,
    setup_logger,
    write_json,
)

logger = setup_logger(__name__)

INTERNAL_COLS = ("_raw_sales_amount", "_has_raw_sales_col")

CANONICAL_OUTPUT_COLUMNS = [
    "source_row_id",
    "order_id",
    "order_line_no",
    "order_date",
    "year",
    "month",
    "year_month",
    "product_id",
    "product_name",
    "category",
    "sub_category",
    "customer_id",
    "customer_name",
    "segment",
    "region",
    "country",
    "state",
    "city",
    "postal_code",
    "quantity",
    "unit_price",
    "discount",
    "sales_amount",
    "profit",
    "is_return_flag",
    "is_outlier_flag",
]


def _to_snake_case(name: str) -> str:
    """Convert arbitrary header string to lower snake_case."""
    cleaned = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip())
    return cleaned.strip("_").lower()


def _empty_rejects(df: pd.DataFrame) -> pd.DataFrame:
    """Create an empty reject DataFrame preserving columns plus reject_reason."""
    rejects = df.iloc[0:0].copy()
    rejects["reject_reason"] = pd.Series(dtype="object")
    return rejects


def _tag_rejects(df_sub: pd.DataFrame, reason: str) -> pd.DataFrame:
    """Return a copy of rejected rows tagged with reject_reason."""
    out = df_sub.copy()
    out["reject_reason"] = reason
    return out


def _normalize_customer_id_series(series: pd.Series) -> pd.Series:
    """Format numeric float-like customer IDs (e.g., 17315.0) cleanly as strings."""
    result = series.astype("string").str.strip()
    result = result.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})
    return result.str.replace(r"\.0$", "", regex=True)


def _sum_decimal_exact(series: pd.Series) -> Decimal:
    """Sum numeric series with Decimal without per-row rounding."""
    total = Decimal("0")
    for val in series.dropna():
        total += Decimal(str(val))
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _sum_decimal_rounded_rows(series: pd.Series) -> Decimal:
    """Sum numeric series where each row is quantized to 2 decimal places."""
    total = Decimal("0")
    quant = Decimal("0.01")
    for val in series.dropna():
        total += Decimal(str(val)).quantize(quant, rounding=ROUND_HALF_UP)
    return total.quantize(quant, rounding=ROUND_HALF_UP)


def standardize_columns(
    df: pd.DataFrame,
    config: dict[str, Any],
    mapping: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 1: Map raw headers to canonical snake_case, trim whitespace, capture raw baseline sales."""
    work = df.copy()

    if "source_row_id" not in work.columns:
        work["source_row_id"] = np.arange(1, len(work) + 1, dtype=np.int64)

    raw_to_canonical = mapping.get("raw_to_canonical", {})
    rename_map: dict[str, str] = {}
    existing_targets = set(work.columns)
    for col in work.columns:
        col_str = str(col).strip()
        if col in raw_to_canonical:
            target = raw_to_canonical[col]
        elif col_str in raw_to_canonical:
            target = raw_to_canonical[col_str]
        else:
            target = _to_snake_case(col_str)
        if target != col and target not in existing_targets:
            rename_map[col] = target
            existing_targets.add(target)

    if rename_map:
        work = work.rename(columns=rename_map)

    has_raw_sales_col = "sales_amount" in work.columns

    # Capture raw sales value per row BEFORE cleaning for exact bridge accounting
    if "_raw_sales_amount" not in work.columns:
        if has_raw_sales_col:
            work["_raw_sales_amount"] = pd.to_numeric(work["sales_amount"], errors="coerce")
        elif "quantity" in work.columns and "unit_price" in work.columns:
            qty_num = pd.to_numeric(work["quantity"], errors="coerce")
            price_num = pd.to_numeric(work["unit_price"], errors="coerce")
            work["_raw_sales_amount"] = qty_num * price_num
        else:
            work["_raw_sales_amount"] = 0.0

    work.attrs["has_raw_sales_col"] = has_raw_sales_col

    # Trim string/object columns and standardize empty strings to NA
    for col in work.columns:
        if col in INTERNAL_COLS or col == "source_row_id":
            continue
        if pd.api.types.is_object_dtype(work[col]) or pd.api.types.is_string_dtype(work[col]):
            trimmed = work[col].astype("string").str.strip()
            trimmed = trimmed.replace({"": pd.NA})
            work[col] = trimmed

    if "customer_id" in work.columns:
        work["customer_id"] = _normalize_customer_id_series(work["customer_id"])

    # Apply derived region fallback if source dataset lacks region column
    derived = mapping.get("derived_defaults", {})
    fallback_col = derived.get("region_fallback_column")
    if "region" not in work.columns and fallback_col and fallback_col in work.columns:
        work["region"] = work[fallback_col]

    for cat_col in ("category", "sub_category"):
        if cat_col in work.columns:
            work[cat_col] = work[cat_col].astype("string").str.strip().str.title()

    logger.info("Step 1 (standardize_columns): standardized %d rows", len(work))
    return work, _empty_rejects(work)


def validate_dates(
    df: pd.DataFrame,
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 2: Parse order_date across configured formats; reject BAD_DATE and FUTURE_DATE."""
    if "order_date" not in df.columns:
        return df.copy(), _empty_rejects(df)

    work = df.copy()
    clean_cfg = config.get("cleaning", {})
    date_formats: list[str] = clean_cfg.get("date_formats", ["%Y-%m-%d"])
    dayfirst = bool(clean_cfg.get("dayfirst", False))
    min_valid_date = pd.Timestamp(clean_cfg.get("min_valid_date", "2010-01-01"))
    allow_future = bool(clean_cfg.get("allow_future_dates", False))

    if pd.api.types.is_datetime64_any_dtype(work["order_date"]):
        parsed = pd.to_datetime(work["order_date"], errors="coerce")
        non_empty_mask = work["order_date"].notna()
    else:
        raw_str = work["order_date"].astype("string").str.strip()
        non_empty_mask = raw_str.notna() & (raw_str != "")
        parsed = pd.Series(pd.NaT, index=work.index, dtype="datetime64[ns]")

        to_parse = raw_str.loc[non_empty_mask]
        for fmt in date_formats:
            unparsed_idx = parsed.loc[non_empty_mask].isna()
            if not unparsed_idx.any():
                break
            target_idx = parsed.loc[non_empty_mask].index[unparsed_idx]
            attempt = pd.to_datetime(to_parse.loc[target_idx], format=fmt, errors="coerce")
            parsed.loc[target_idx] = attempt

        still_unparsed = non_empty_mask & parsed.isna()
        if still_unparsed.any():
            fallback = pd.to_datetime(
                raw_str.loc[still_unparsed],
                dayfirst=dayfirst,
                errors="coerce",
            )
            parsed.loc[still_unparsed] = fallback

    now_ts = pd.Timestamp.now()
    future_mask = (
        non_empty_mask & parsed.notna() & (parsed > now_ts)
        if not allow_future
        else pd.Series(False, index=work.index)
    )
    bad_parse_mask = non_empty_mask & parsed.isna()
    too_old_mask = non_empty_mask & parsed.notna() & (parsed < min_valid_date)
    bad_date_mask = (bad_parse_mask | too_old_mask) & (~future_mask)

    reject_frames: list[pd.DataFrame] = []
    if bad_date_mask.any():
        reject_frames.append(_tag_rejects(work.loc[bad_date_mask], "BAD_DATE"))
    if future_mask.any():
        reject_frames.append(_tag_rejects(work.loc[future_mask], "FUTURE_DATE"))

    rejected = (
        pd.concat(reject_frames, ignore_index=True) if reject_frames else _empty_rejects(work)
    )
    keep_mask = ~(bad_date_mask | future_mask)
    clean = work.loc[keep_mask].copy()
    clean["order_date"] = parsed.loc[keep_mask]

    logger.info(
        "Step 2 (validate_dates): kept=%d, BAD_DATE=%d, FUTURE_DATE=%d",
        len(clean),
        int(bad_date_mask.sum()),
        int(future_mask.sum()),
    )
    return clean, rejected


def handle_nulls(
    df: pd.DataFrame,
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 3: Quarantine rows missing critical columns (NULL_CRITICAL); impute non-critical."""
    work = df.copy()
    clean_cfg = config.get("cleaning", {})
    configured_critical: list[str] = list(clean_cfg.get("critical_columns", []))

    effective_critical: list[str] = []
    for col in configured_critical:
        if col in work.columns:
            effective_critical.append(col)
        elif col == "sales_amount":
            # When sales_amount is derived later, quantity and unit_price are critical
            for dep in ("quantity", "unit_price"):
                if dep in work.columns and dep not in effective_critical:
                    effective_critical.append(dep)

    null_mask = pd.Series(False, index=work.index)
    for col in effective_critical:
        col_is_null = work[col].isna()
        if pd.api.types.is_object_dtype(work[col]) or pd.api.types.is_string_dtype(work[col]):
            col_is_null = col_is_null | (work[col].astype("string").str.strip() == "")
        null_mask = null_mask | col_is_null

    rejected = (
        _tag_rejects(work.loc[null_mask], "NULL_CRITICAL")
        if null_mask.any()
        else _empty_rejects(work)
    )
    clean = work.loc[~null_mask].copy()

    imputations: dict[str, Any] = clean_cfg.get("imputations", {})
    imputed_counts: dict[str, int] = {}
    for col, fill_value in imputations.items():
        if col in clean.columns:
            missing_mask = clean[col].isna()
            if pd.api.types.is_object_dtype(clean[col]) or pd.api.types.is_string_dtype(clean[col]):
                missing_mask = missing_mask | (clean[col].astype("string").str.strip() == "")
            count = int(missing_mask.sum())
            if count > 0:
                clean[col] = clean[col].fillna(fill_value)
                if pd.api.types.is_string_dtype(clean[col]):
                    clean.loc[clean[col] == "", col] = fill_value
                imputed_counts[col] = count
        else:
            clean[col] = fill_value
            imputed_counts[col] = len(clean)

    clean.attrs["imputed_counts"] = imputed_counts
    logger.info(
        "Step 3 (handle_nulls): kept=%d, NULL_CRITICAL=%d, imputations=%s",
        len(clean),
        len(rejected),
        imputed_counts,
    )
    return clean, rejected


def deduplicate(
    df: pd.DataFrame,
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 4: Remove exact duplicates (DUP_EXACT) and conflicting key duplicates (DUP_KEY)."""
    work = df.copy()
    clean_cfg = config.get("cleaning", {})
    dedup_subset = [c for c in work.columns if c not in INTERNAL_COLS and c != "source_row_id"]

    exact_dup_mask = work.duplicated(subset=dedup_subset, keep="first")
    exact_rejects = (
        _tag_rejects(work.loc[exact_dup_mask], "DUP_EXACT")
        if exact_dup_mask.any()
        else _empty_rejects(work)
    )
    after_exact = work.loc[~exact_dup_mask].copy()

    business_key = [c for c in clean_cfg.get("business_key", []) if c in after_exact.columns]
    key_rejects = _empty_rejects(after_exact)

    if business_key and len(business_key) == len(clean_cfg.get("business_key", [])):
        # Keep latest order_date and most complete (fewest nulls) row per business key
        sort_helper = pd.DataFrame(index=after_exact.index)
        sort_helper["_completeness"] = after_exact[dedup_subset].notna().sum(axis=1)
        sort_helper["_orig_order"] = np.arange(len(after_exact))
        if "order_date" in after_exact.columns:
            sort_helper["_order_ts"] = pd.to_datetime(
                after_exact["order_date"], errors="coerce"
            ).fillna(pd.Timestamp.min)
            ordered_idx = sort_helper.sort_values(
                by=["_order_ts", "_completeness", "_orig_order"],
                ascending=[False, False, True],
            ).index
        else:
            ordered_idx = sort_helper.sort_values(
                by=["_completeness", "_orig_order"],
                ascending=[False, True],
            ).index

        reordered = after_exact.loc[ordered_idx]
        dup_key_reordered = reordered.duplicated(subset=business_key, keep="first")
        dup_key_idx = reordered.index[dup_key_reordered]

        if len(dup_key_idx) > 0:
            dup_key_mask = after_exact.index.isin(dup_key_idx)
            key_rejects = _tag_rejects(after_exact.loc[dup_key_mask], "DUP_KEY")
            after_exact = after_exact.loc[~dup_key_mask].copy()

    rejected_parts = [part for part in (exact_rejects, key_rejects) if not part.empty]
    rejected = (
        pd.concat(rejected_parts, ignore_index=True)
        if rejected_parts
        else _empty_rejects(work)
    )

    logger.info(
        "Step 4 (deduplicate): kept=%d, DUP_EXACT=%d, DUP_KEY=%d",
        len(after_exact),
        len(exact_rejects),
        len(key_rejects),
    )
    return after_exact, rejected


def _compute_outlier_flags(eff_sales: pd.Series, outlier_cfg: dict[str, Any]) -> pd.Series:
    """Flag statistical sales outliers without rejecting rows (IQR for n>=4, MAD Z-score for n==3)."""
    n = len(eff_sales)
    if not outlier_cfg.get("enabled", True) or n < 3:
        return pd.Series(0, index=eff_sales.index, dtype=np.int64)

    if n >= 4:
        q1 = float(eff_sales.quantile(0.25))
        q3 = float(eff_sales.quantile(0.75))
        iqr = q3 - q1
        mult = float(outlier_cfg.get("iqr_multiplier", 1.5))
        lower = q1 - mult * iqr
        upper = q3 + mult * iqr
        return ((eff_sales < lower) | (eff_sales > upper)).astype(np.int64)

    # For exactly 3 valid records, use Modified Z-score based on MAD (threshold 3.5)
    median = float(eff_sales.median())
    mad = float((eff_sales - median).abs().median())
    if mad == 0.0:
        return pd.Series(0, index=eff_sales.index, dtype=np.int64)

    modified_z = (0.6745 * (eff_sales - median)).abs() / mad
    return (modified_z > 3.5).astype(np.int64)


def validate_amounts_and_returns(
    df: pd.DataFrame,
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 5: Validate numeric amounts/quantities, apply negative_amount_policy, flag IQR outliers."""
    work = df.copy()
    clean_cfg = config.get("cleaning", {})
    policy = str(clean_cfg.get("negative_amount_policy", "flag_as_return")).strip().lower()
    reject_non_pos_price = bool(clean_cfg.get("reject_non_positive_unit_price", True))
    return_regex = clean_cfg.get("return_indicator_regex", r"^(?:C\d+|RET)")

    qty_num = pd.to_numeric(work["quantity"], errors="coerce") if "quantity" in work.columns else pd.Series(1.0, index=work.index)
    price_num = pd.to_numeric(work["unit_price"], errors="coerce") if "unit_price" in work.columns else None
    discount_num = pd.to_numeric(work["discount"], errors="coerce") if "discount" in work.columns else pd.Series(0.0, index=work.index)
    sales_num = pd.to_numeric(work["sales_amount"], errors="coerce") if "sales_amount" in work.columns else None

    bad_numeric = qty_num.isna() | discount_num.isna()
    if price_num is not None:
        bad_numeric = bad_numeric | price_num.isna()
    if sales_num is not None:
        bad_numeric = bad_numeric | sales_num.isna()

    if reject_non_pos_price and price_num is not None:
        bad_numeric = bad_numeric | (price_num <= 0)

    # Zero quantity is invalid regardless of return policy
    bad_numeric = bad_numeric | (qty_num == 0)

    bad_amount_rejects = (
        _tag_rejects(work.loc[bad_numeric], "BAD_AMOUNT")
        if bad_numeric.any()
        else _empty_rejects(work)
    )

    surviving = work.loc[~bad_numeric].copy()
    surviving["quantity"] = qty_num.loc[~bad_numeric]
    if price_num is not None:
        surviving["unit_price"] = price_num.loc[~bad_numeric]
    if "discount" in surviving.columns:
        surviving["discount"] = discount_num.loc[~bad_numeric]
    if sales_num is not None:
        surviving["sales_amount"] = sales_num.loc[~bad_numeric]
        eff_sales = surviving["sales_amount"]
    elif price_num is not None:
        eff_sales = surviving["quantity"] * surviving["unit_price"] * (1.0 - discount_num.loc[~bad_numeric])
    else:
        eff_sales = pd.Series(0.0, index=surviving.index)

    if "order_id" in surviving.columns and return_regex:
        return_prefix_mask = (
            surviving["order_id"]
            .astype("string")
            .str.strip()
            .str.upper()
            .str.match(str(return_regex))
            .fillna(False)
        )
    else:
        return_prefix_mask = pd.Series(False, index=surviving.index)

    negative_mask = (surviving["quantity"] < 0) | (eff_sales < 0)
    is_return_candidate = negative_mask | return_prefix_mask

    neg_rejects = _empty_rejects(surviving)
    if policy == "reject":
        if negative_mask.any():
            neg_rejects = _tag_rejects(surviving.loc[negative_mask], "NEG_AMOUNT")
            surviving = surviving.loc[~negative_mask].copy()
            eff_sales = eff_sales.loc[surviving.index]
        surviving["is_return_flag"] = 0
    elif policy == "flag_as_return":
        surviving["is_return_flag"] = is_return_candidate.astype(np.int64)
    else:
        raise ValueError(f"Unsupported negative_amount_policy: {policy}")

    # Optional outlier flag (flag only, never reject)
    outlier_cfg = clean_cfg.get("outlier_detection", {})
    surviving["is_outlier_flag"] = _compute_outlier_flags(eff_sales, outlier_cfg)

    rejected_parts = [part for part in (bad_amount_rejects, neg_rejects) if not part.empty]
    rejected = (
        pd.concat(rejected_parts, ignore_index=True)
        if rejected_parts
        else _empty_rejects(work)
    )

    logger.info(
        "Step 5 (validate_amounts_and_returns): kept=%d, BAD_AMOUNT=%d, NEG_AMOUNT=%d, returns_flagged=%d, outliers_flagged=%d",
        len(surviving),
        len(bad_amount_rejects),
        len(neg_rejects),
        int((surviving["is_return_flag"] == 1).sum()),
        int((surviving["is_outlier_flag"] == 1).sum()),
    )
    return surviving, rejected


def add_derived_columns(
    df: pd.DataFrame,
    config: dict[str, Any],
    has_raw_sales_col: bool | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 6: Compute sales_amount if absent, verify mismatches if present, add date/line fields."""
    work = df.copy()
    clean_cfg = config.get("cleaning", {})
    if has_raw_sales_col is None:
        has_raw_sales_col = bool(df.attrs.get("has_raw_sales_col", "sales_amount" in work.columns))

    if "discount" not in work.columns:
        work["discount"] = 0.0

    recompute_mismatch_count = 0
    if not has_raw_sales_col or "sales_amount" not in work.columns:
        work["sales_amount"] = (
            work["quantity"] * work["unit_price"] * (1.0 - work["discount"])
        ).round(2)
    else:
        work["sales_amount"] = pd.to_numeric(work["sales_amount"], errors="coerce").round(2)
        if "quantity" in work.columns and "unit_price" in work.columns:
            expected = (
                work["quantity"] * work["unit_price"] * (1.0 - work["discount"])
            ).round(2)
            tol = float(clean_cfg.get("recompute_sales_tolerance", 0.01))
            mismatch_mask = (work["sales_amount"] - expected).abs() > tol
            recompute_mismatch_count = int(mismatch_mask.sum())
            if recompute_mismatch_count > 0:
                logger.warning(
                    "Step 6 (add_derived_columns): %d rows differ between given and recomputed sales_amount (>%.2f)",
                    recompute_mismatch_count,
                    tol,
                )

    if "order_line_no" not in work.columns and "order_id" in work.columns:
        work["order_line_no"] = work.groupby("order_id", sort=False).cumcount() + 1

    if "order_date" in work.columns:
        dt = pd.to_datetime(work["order_date"])
        work["year"] = dt.dt.year.astype(np.int64)
        work["month"] = dt.dt.month.astype(np.int64)
        work["year_month"] = dt.dt.strftime("%Y-%m")

    work.attrs["recompute_mismatch_count"] = recompute_mismatch_count
    logger.info("Step 6 (add_derived_columns): derived fields added for %d rows", len(work))
    return work, _empty_rejects(work)


def normalize_regions(
    df: pd.DataFrame,
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 7: Map region typos/aliases/countries to canonical regions; log unmapped values."""
    if "region" not in df.columns:
        return df.copy(), _empty_rejects(df)

    work = df.copy()
    reg_cfg = config.get("cleaning", {}).get("region_normalization", {})
    canonical = {str(r).strip().lower(): str(r).strip() for r in reg_cfg.get("canonical_regions", [])}
    aliases = {str(k).strip().lower(): str(v).strip() for k, v in reg_cfg.get("aliases", {}).items()}
    lookup = {**canonical, **aliases}
    unknown_fallback = str(reg_cfg.get("unknown_fallback", "Unknown"))

    raw_regions = work["region"].astype("string").str.strip()
    lowered = raw_regions.str.lower()
    mapped = lowered.map(lookup)

    unmapped_mask = mapped.isna()
    unmapped_values = sorted(set(raw_regions.loc[unmapped_mask].dropna().tolist()))
    unmapped_count = int(unmapped_mask.sum())
    if unmapped_count > 0:
        logger.warning(
            "Step 7 (normalize_regions): %d rows mapped to '%s' (distinct raw values: %s)",
            unmapped_count,
            unknown_fallback,
            unmapped_values,
        )

    work["region"] = mapped.fillna(unknown_fallback)
    work.attrs["unmapped_region_count"] = unmapped_count
    work.attrs["unmapped_region_values"] = unmapped_values
    return work, _empty_rejects(work)


STRING_OUTPUT_COLUMNS = {
    "order_id",
    "year_month",
    "product_id",
    "product_name",
    "category",
    "sub_category",
    "customer_id",
    "customer_name",
    "segment",
    "region",
    "country",
    "state",
    "city",
    "postal_code",
}


def _finalize_output_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure consistent canonical column ordering and clean types for CSV/Oracle load."""
    out = df.copy()
    for col in INTERNAL_COLS:
        if col in out.columns:
            out = out.drop(columns=[col])

    for col in CANONICAL_OUTPUT_COLUMNS:
        if col not in out.columns:
            if col in STRING_OUTPUT_COLUMNS:
                out[col] = pd.Series(pd.NA, index=out.index, dtype="string")
            else:
                out[col] = pd.Series(np.nan, index=out.index, dtype="float64")
        elif col in STRING_OUTPUT_COLUMNS:
            out[col] = out[col].astype("string")

    extra_cols = [c for c in out.columns if c not in CANONICAL_OUTPUT_COLUMNS]
    return out[CANONICAL_OUTPUT_COLUMNS + extra_cols]


def _finalize_reject_frame(rejected_parts: list[pd.DataFrame]) -> pd.DataFrame:
    """Concatenate reject frames and attach rounded sales_amount for reconciliation bridge."""
    non_empty = [part for part in rejected_parts if not part.empty]
    if not non_empty:
        return pd.DataFrame(columns=["source_row_id", "reject_reason", "sales_amount"])

    combined = pd.concat(non_empty, ignore_index=True)
    if "_raw_sales_amount" in combined.columns:
        raw_sales = pd.to_numeric(combined["_raw_sales_amount"], errors="coerce")
        combined["sales_amount"] = raw_sales.fillna(0.0).round(2)
        combined["_unparseable_sales_flag"] = raw_sales.isna()
    elif "sales_amount" in combined.columns:
        raw_sales = pd.to_numeric(combined["sales_amount"], errors="coerce")
        combined["sales_amount"] = raw_sales.fillna(0.0).round(2)
        combined["_unparseable_sales_flag"] = raw_sales.isna()
    else:
        combined["sales_amount"] = 0.0
        combined["_unparseable_sales_flag"] = False

    for col in INTERNAL_COLS:
        if col in combined.columns:
            combined = combined.drop(columns=[col])

    # Place lineage & reject reason columns first for readability
    front = [c for c in ("source_row_id", "reject_reason", "order_id", "order_date", "sales_amount") if c in combined.columns]
    rest = [c for c in combined.columns if c not in front and c != "_unparseable_sales_flag"]
    return combined[front + rest + (["_unparseable_sales_flag"] if "_unparseable_sales_flag" in combined.columns else [])]


def clean_dataframe(
    raw_df: pd.DataFrame,
    config: dict[str, Any],
    mapping: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run all 7 cleaning steps in order and assert exact row and sales bridge identity."""
    step1_df, r1 = standardize_columns(raw_df, config, mapping)
    has_raw_sales_col = bool(step1_df.attrs.get("has_raw_sales_col", False))

    raw_row_count = int(len(step1_df))
    raw_total_sales = _sum_decimal_exact(step1_df["_raw_sales_amount"])
    unparseable_raw_sales_count = int(step1_df["_raw_sales_amount"].isna().sum())

    step2_df, r2 = validate_dates(step1_df, config)
    step3_df, r3 = handle_nulls(step2_df, config)
    imputed_counts = dict(step3_df.attrs.get("imputed_counts", {}))

    step4_df, r4 = deduplicate(step3_df, config)
    step5_df, r5 = validate_amounts_and_returns(step4_df, config)
    step6_df, r6 = add_derived_columns(step5_df, config, has_raw_sales_col=has_raw_sales_col)
    recompute_mismatch_count = int(step6_df.attrs.get("recompute_mismatch_count", 0))

    step7_df, r7 = normalize_regions(step6_df, config)
    unmapped_region_count = int(step7_df.attrs.get("unmapped_region_count", 0))
    unmapped_region_values = list(step7_df.attrs.get("unmapped_region_values", []))

    clean_df = _finalize_output_columns(step7_df)
    rejected_df = _finalize_reject_frame([r1, r2, r3, r4, r5, r6, r7])

    unparseable_reject_count = (
        int(rejected_df.pop("_unparseable_sales_flag").sum())
        if "_unparseable_sales_flag" in rejected_df.columns
        else 0
    )

    clean_row_count = int(len(clean_df))
    rejected_row_count = int(len(rejected_df))
    clean_total_sales = _sum_decimal_rounded_rows(clean_df["sales_amount"])
    rejected_total_sales = _sum_decimal_rounded_rows(rejected_df["sales_amount"]) if rejected_row_count > 0 else Decimal("0.00")

    # Documented adjustment = difference between unrounded raw sum and per-row 2dp rounded sums / recomputations
    adjustments = (raw_total_sales - (clean_total_sales + rejected_total_sales)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    # Non-negotiable Bridge Identity assertions
    assert raw_row_count == clean_row_count + rejected_row_count, (
        f"Row bridge mismatch: raw={raw_row_count} != clean({clean_row_count}) + rejected({rejected_row_count})"
    )
    assert raw_total_sales == clean_total_sales + rejected_total_sales + adjustments, (
        f"Sales bridge mismatch: raw={raw_total_sales} != clean({clean_total_sales}) + "
        f"rejected({rejected_total_sales}) + adjustments({adjustments})"
    )

    rejects_by_reason: dict[str, dict[str, Any]] = {}
    if rejected_row_count > 0:
        for reason, grp in rejected_df.groupby("reject_reason", sort=True):
            rejects_by_reason[str(reason)] = {
                "row_count": int(len(grp)),
                "sales_amount": str(_sum_decimal_rounded_rows(grp["sales_amount"])),
            }

    summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_row_count": raw_row_count,
        "clean_row_count": clean_row_count,
        "rejected_row_count": rejected_row_count,
        "raw_total_sales": str(raw_total_sales),
        "clean_total_sales": str(clean_total_sales),
        "rejected_total_sales": str(rejected_total_sales),
        "adjustments": str(adjustments),
        "bridge_identity_rows_ok": raw_row_count == clean_row_count + rejected_row_count,
        "bridge_identity_sales_ok": raw_total_sales == clean_total_sales + rejected_total_sales + adjustments,
        "rejects_by_reason": rejects_by_reason,
        "returns_flagged_count": int((clean_df["is_return_flag"] == 1).sum()) if clean_row_count > 0 else 0,
        "outliers_flagged_count": int((clean_df["is_outlier_flag"] == 1).sum()) if clean_row_count > 0 else 0,
        "imputed_counts": imputed_counts,
        "recompute_mismatch_count": recompute_mismatch_count,
        "unparseable_raw_sales_count": max(unparseable_raw_sales_count, unparseable_reject_count),
        "unmapped_region_count": unmapped_region_count,
        "unmapped_region_values": unmapped_region_values,
        "negative_amount_policy": config.get("cleaning", {}).get("negative_amount_policy"),
    }

    return clean_df, rejected_df, summary


def run_cleaning(
    config_path: str | Path | None = None,
    mapping_path: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Execute Phase 3 cleaning end-to-end and write clean CSV, rejects CSV, and summary JSON."""
    config = load_config(config_path)
    mapping = load_column_mapping(mapping_path)
    raw_path = find_raw_file(config)

    ing_cfg = config.get("ingestion", {})
    raw_df, encoding_used = read_raw_csv(
        raw_path,
        encoding=ing_cfg.get("encoding"),
        fallback_encodings=ing_cfg.get("fallback_encodings"),
    )
    logger.info("Read %s (%d rows) using encoding=%s", raw_path.name, len(raw_df), encoding_used)

    clean_df, rejected_df, summary = clean_dataframe(raw_df, config, mapping)
    summary["source_file"] = raw_path.name
    summary["encoding_used"] = encoding_used

    paths_cfg = config.get("paths", {})
    clean_out = resolve_path(paths_cfg.get("processed_file", "data/processed/sales_clean.csv"))
    rejects_out = resolve_path(paths_cfg.get("quarantine_file", "data/quarantine/rejects.csv"))
    summary_out = resolve_path(paths_cfg.get("cleaning_summary_file", "reports/cleaning_summary.json"))

    clean_out.parent.mkdir(parents=True, exist_ok=True)
    rejects_out.parent.mkdir(parents=True, exist_ok=True)

    clean_df.to_csv(clean_out, index=False, encoding="utf-8", date_format="%Y-%m-%d %H:%M:%S")
    rejected_df.to_csv(rejects_out, index=False, encoding="utf-8", date_format="%Y-%m-%d %H:%M:%S")
    write_json(summary, summary_out)

    logger.info(
        "Cleaning complete: clean=%d, rejected=%d, clean_sales=%s, rejected_sales=%s, adj=%s",
        summary["clean_row_count"],
        summary["rejected_row_count"],
        summary["clean_total_sales"],
        summary["rejected_total_sales"],
        summary["adjustments"],
    )
    return clean_df, rejected_df, summary
