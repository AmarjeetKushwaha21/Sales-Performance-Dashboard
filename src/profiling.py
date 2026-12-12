"""Raw dataset profiling, baseline calculation, and data quality reporting."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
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


def _first_present(columns: pd.Index, candidates: list[str]) -> str | None:
    """Return the first candidate column name present in the DataFrame (case-sensitive, then insensitive)."""
    col_set = set(columns)
    for name in candidates:
        if name in col_set:
            return name
    lower_map = {str(col).strip().lower(): str(col) for col in columns}
    for name in candidates:
        match = lower_map.get(name.strip().lower())
        if match is not None:
            return match
    return None


def _compute_null_stats(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Compute dtype, null count, null %, and distinct count per column."""
    row_count = len(df)
    stats: list[dict[str, Any]] = []
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        null_pct = round((null_count / row_count) * 100, 4) if row_count > 0 else 0.0
        stats.append(
            {
                "column": str(col),
                "dtype": str(df[col].dtype),
                "null_count": null_count,
                "null_pct": null_pct,
                "distinct_non_null": int(df[col].nunique(dropna=True)),
            }
        )
    return stats


def _compute_duplicate_stats(
    df: pd.DataFrame,
    business_key_candidates: list[str],
) -> dict[str, Any]:
    """Compute exact full-row duplicates and business-key duplicates."""
    exact_dups = int(df.duplicated(keep="first").sum())
    exact_all_involved = int(df.duplicated(keep=False).sum())

    available_keys = [col for col in business_key_candidates if col in df.columns]
    key_dups: int | None = None
    if available_keys:
        key_dups = int(df.duplicated(subset=available_keys, keep="first").sum())

    return {
        "exact_duplicate_rows_extra": exact_dups,
        "exact_duplicate_rows_all_involved": exact_all_involved,
        "business_key_columns_used": available_keys,
        "business_key_duplicate_rows_extra": key_dups,
    }


def _compute_numeric_stats(df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Compute range, negative/zero counts, and top/bottom values for numeric columns."""
    results: dict[str, dict[str, Any]] = {}
    for col in df.columns:
        series = pd.to_numeric(df[col], errors="coerce")
        non_null = series.dropna()
        if non_null.empty:
            continue
        # Only profile as numeric if column is already numeric or >=50% non-null values parse numerically
        orig_non_null = int(df[col].notna().sum())
        if not pd.api.types.is_numeric_dtype(df[col]) and (
            orig_non_null == 0 or (len(non_null) / orig_non_null) < 0.5
        ):
            continue

        sorted_vals = non_null.sort_values()
        results[str(col)] = {
            "count": int(len(non_null)),
            "non_numeric_count": int(orig_non_null - len(non_null)),
            "min": float(non_null.min()),
            "max": float(non_null.max()),
            "mean": round(float(non_null.mean()), 4),
            "median": float(non_null.median()),
            "negative_count": int((non_null < 0).sum()),
            "zero_count": int((non_null == 0).sum()),
            "bottom_5_values": [float(v) for v in sorted_vals.head(5).tolist()],
            "top_5_values": [float(v) for v in sorted_vals.tail(5).iloc[::-1].tolist()],
        }
    return results


def _compute_date_stats(
    df: pd.DataFrame,
    date_candidates: list[str],
    date_formats: list[str],
) -> dict[str, dict[str, Any]]:
    """Check date parse failure counts per configured format and combined."""
    results: dict[str, dict[str, Any]] = {}
    for col in date_candidates:
        if col not in df.columns:
            continue
        raw_str = df[col].dropna().astype(str).str.strip()
        non_empty = raw_str[raw_str != ""]
        total_non_empty = int(len(non_empty))

        per_format_failures: dict[str, int] = {}
        combined_parsed = pd.Series(pd.NaT, index=non_empty.index, dtype="datetime64[ns]")

        for fmt in date_formats:
            parsed = pd.to_datetime(non_empty, format=fmt, errors="coerce")
            per_format_failures[fmt] = int(parsed.isna().sum())
            mask = combined_parsed.isna() & parsed.notna()
            combined_parsed.loc[mask] = parsed.loc[mask]

        # Fallback generic parse for remaining unparsed strings
        remaining_mask = combined_parsed.isna()
        if remaining_mask.any():
            fallback_parsed = pd.to_datetime(non_empty.loc[remaining_mask], errors="coerce")
            combined_parsed.loc[remaining_mask] = fallback_parsed

        valid_dates = combined_parsed.dropna()
        results[col] = {
            "non_empty_count": total_non_empty,
            "per_format_failure_counts": per_format_failures,
            "combined_unparseable_count": int(combined_parsed.isna().sum()),
            "min_parsed_date": str(valid_dates.min()) if not valid_dates.empty else None,
            "max_parsed_date": str(valid_dates.max()) if not valid_dates.empty else None,
        }
    return results


def _compute_categorical_stats(
    df: pd.DataFrame,
    categorical_candidates: list[str],
) -> dict[str, dict[str, Any]]:
    """Inspect distinct values and top/bottom frequencies for categorical columns."""
    results: dict[str, dict[str, Any]] = {}
    for col in df.columns:
        is_candidate = str(col) in categorical_candidates
        is_low_card_obj = (
            pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col])
        ) and df[col].nunique(dropna=True) <= 100
        if not (is_candidate or is_low_card_obj):
            continue

        counts = df[col].astype("string").str.strip().value_counts(dropna=True)
        top_10 = {str(k): int(v) for k, v in counts.head(10).items()}
        bottom_10 = {str(k): int(v) for k, v in counts.tail(10).items()}
        results[str(col)] = {
            "distinct_count": int(len(counts)),
            "top_10_values": top_10,
            "bottom_10_values": bottom_10,
        }
    return results


def _sum_decimal(series: pd.Series) -> Decimal:
    """Sum numeric values using Decimal to avoid floating-point drift."""
    total = Decimal("0")
    for val in series.dropna():
        total += Decimal(str(val))
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compute_baseline_metrics(
    df: pd.DataFrame,
    config: dict[str, Any],
    source_file: str,
    encoding_used: str,
) -> dict[str, Any]:
    """Compute raw baseline truth (row count, total sales, quantity) for reconciliation."""
    prof_cfg = config.get("profiling", {})
    sales_col = _first_present(df.columns, prof_cfg.get("raw_sales_column_candidates", []))
    qty_col = _first_present(df.columns, prof_cfg.get("raw_quantity_column_candidates", []))
    price_col = _first_present(df.columns, prof_cfg.get("raw_unit_price_column_candidates", []))

    raw_row_count = int(len(df))
    raw_total_quantity: float | None = None
    if qty_col is not None:
        qty_numeric = pd.to_numeric(df[qty_col], errors="coerce")
        raw_total_quantity = float(qty_numeric.sum())

    if sales_col is not None:
        sales_numeric = pd.to_numeric(df[sales_col], errors="coerce")
        raw_total_sales = str(_sum_decimal(sales_numeric))
        sales_basis = f"direct_column:{sales_col}"
    elif qty_col is not None and price_col is not None:
        qty_numeric = pd.to_numeric(df[qty_col], errors="coerce")
        price_numeric = pd.to_numeric(df[price_col], errors="coerce")
        line_sales = qty_numeric * price_numeric
        raw_total_sales = str(_sum_decimal(line_sales))
        sales_basis = f"computed:{qty_col}*{price_col}"
    else:
        raise ValueError(
            "Unable to compute baseline raw_total_sales: neither a raw sales column nor "
            "(quantity, unit_price) columns were found. Check profiling candidates in config.yaml."
        )

    return {
        "source_file": source_file,
        "encoding_used": encoding_used,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_row_count": raw_row_count,
        "raw_total_sales": raw_total_sales,
        "sales_basis": sales_basis,
        "raw_total_quantity": raw_total_quantity,
        "detected_columns": {
            "sales_column": sales_col,
            "quantity_column": qty_col,
            "unit_price_column": price_col,
        },
    }


def _render_profiling_markdown(profile: dict[str, Any], baseline: dict[str, Any]) -> str:
    """Format raw profiling JSON and baseline metrics into a readable Markdown report."""
    lines: list[str] = [
        "# Raw Dataset Profiling Report",
        "",
        f"- **Source file**: `{profile['source_file']}`",
        f"- **Encoding used**: `{profile['encoding_used']}`",
        f"- **Generated at (UTC)**: `{profile['generated_at_utc']}`",
        f"- **Raw row count**: `{baseline['raw_row_count']:,}`",
        f"- **Raw column count**: `{profile['column_count']}`",
        f"- **Baseline total sales (`{baseline['sales_basis']}`)**: `{baseline['raw_total_sales']}`",
        "",
        "## 1. Columns, Data Types & Nulls",
        "",
        "| Column | Dtype | Null Count | Null % | Distinct Non-Null |",
        "|---|---|---:|---:|---:|",
    ]
    for col_stat in profile["columns"]:
        lines.append(
            f"| `{col_stat['column']}` | `{col_stat['dtype']}` | "
            f"{col_stat['null_count']:,} | {col_stat['null_pct']:.2f}% | "
            f"{col_stat['distinct_non_null']:,} |"
        )

    dups = profile["duplicates"]
    lines.extend(
        [
            "",
            "## 2. Duplicate Summary",
            "",
            f"- **Exact full-row extra duplicates**: `{dups['exact_duplicate_rows_extra']:,}`",
            f"- **Exact duplicate rows (all occurrences)**: `{dups['exact_duplicate_rows_all_involved']:,}`",
            f"- **Business key columns checked**: `{dups['business_key_columns_used']}`",
            f"- **Business key extra duplicates**: `{dups['business_key_duplicate_rows_extra']}`",
            "",
            "## 3. Numeric Ranges & Negatives",
            "",
            "| Column | Count | Non-Numeric | Min | Max | Mean | Median | Negatives | Zeros |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for col_name, stats in profile["numeric_summary"].items():
        lines.append(
            f"| `{col_name}` | {stats['count']:,} | {stats['non_numeric_count']:,} | "
            f"{stats['min']} | {stats['max']} | {stats['mean']} | {stats['median']} | "
            f"{stats['negative_count']:,} | {stats['zero_count']:,} |"
        )

    lines.extend(["", "## 4. Date Parse Diagnostics", ""])
    if not profile["date_summary"]:
        lines.append("_No configured date candidate columns matched._")
    else:
        for col_name, d_stats in profile["date_summary"].items():
            lines.extend(
                [
                    f"### Column `{col_name}`",
                    f"- Non-empty values: `{d_stats['non_empty_count']:,}`",
                    f"- Combined unparseable count: `{d_stats['combined_unparseable_count']:,}`",
                    f"- Min / Max parsed date: `{d_stats['min_parsed_date']}` to `{d_stats['max_parsed_date']}`",
                    "",
                    "| Format | Parse Failure Count |",
                    "|---|---:|",
                ]
            )
            for fmt, fail_cnt in d_stats["per_format_failure_counts"].items():
                lines.append(f"| `{fmt}` | {fail_cnt:,} |")
            lines.append("")

    lines.extend(["## 5. Categorical Distributions (Top 10 / Bottom 10)", ""])
    if not profile["categorical_summary"]:
        lines.append("_No categorical candidate columns matched._")
    else:
        for col_name, c_stats in profile["categorical_summary"].items():
            lines.append(
                f"### Column `{col_name}` (`{c_stats['distinct_count']:,}` distinct values)"
            )
            lines.append("")
            lines.append("- **Top 10**: " + ", ".join(f"`{k}` ({v:,})" for k, v in c_stats["top_10_values"].items()))
            lines.append("- **Bottom 10**: " + ", ".join(f"`{k}` ({v:,})" for k, v in c_stats["bottom_10_values"].items()))
            lines.append("")

    return "\n".join(lines)


def run_profiling(config_path: str | Path | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Execute Phase 2 profiling and write profiling JSON/MD, baseline.json, and 1k sample."""
    config = load_config(config_path)
    raw_path = find_raw_file(config)
    ing_cfg = config.get("ingestion", {})
    df, encoding_used = read_raw_csv(
        raw_path,
        encoding=ing_cfg.get("encoding"),
        fallback_encodings=ing_cfg.get("fallback_encodings"),
    )
    logger.info("Loaded raw CSV %s (%d rows, %d cols) with encoding=%s", raw_path.name, len(df), len(df.columns), encoding_used)

    prof_cfg = config.get("profiling", {})
    clean_cfg = config.get("cleaning", {})
    rel_source = str(raw_path.as_posix())

    profile: dict[str, Any] = {
        "source_file": raw_path.name,
        "encoding_used": encoding_used,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "column_names": [str(c) for c in df.columns],
        "columns": _compute_null_stats(df),
        "duplicates": _compute_duplicate_stats(df, prof_cfg.get("raw_business_key_candidates", [])),
        "numeric_summary": _compute_numeric_stats(df),
        "date_summary": _compute_date_stats(
            df,
            prof_cfg.get("raw_date_column_candidates", []),
            clean_cfg.get("date_formats", []),
        ),
        "categorical_summary": _compute_categorical_stats(
            df,
            prof_cfg.get("categorical_candidates", []),
        ),
    }

    baseline = compute_baseline_metrics(df, config, source_file=raw_path.name, encoding_used=encoding_used)

    paths_cfg = config.get("paths", {})
    prof_json_path = resolve_path(paths_cfg.get("profiling_json_file", "reports/profiling_raw.json"))
    prof_md_path = resolve_path(paths_cfg.get("profiling_md_file", "reports/profiling_raw.md"))
    baseline_path = resolve_path(paths_cfg.get("baseline_file", "reports/baseline.json"))

    write_json(profile, prof_json_path)
    write_json(baseline, baseline_path)

    prof_md_path.parent.mkdir(parents=True, exist_ok=True)
    prof_md_path.write_text(_render_profiling_markdown(profile, baseline), encoding="utf-8")

    # Save a deterministic 1,000-row sample into data/sample/ for lightweight inspection & tests
    sample_rows = int(ing_cfg.get("sample_rows", 1000))
    sample_path = resolve_path(paths_cfg.get("sample_file", "data/sample/sales_sample_1000.csv"))
    if not sample_path.exists() and len(df) > 0:
        sample_path.parent.mkdir(parents=True, exist_ok=True)
        n_sample = min(sample_rows, len(df))
        df.sample(n=n_sample, random_state=42).to_csv(sample_path, index=False, encoding="utf-8")
        logger.info("Saved %d-row sample to %s", n_sample, sample_path)

    logger.info(
        "Profiling complete (%s). Baseline rows=%d, total_sales=%s",
        rel_source,
        baseline["raw_row_count"],
        baseline["raw_total_sales"],
    )
    return profile, baseline


def _load_json(path: Path) -> dict[str, Any]:
    """Load a required JSON artifact file."""
    if not path.exists():
        raise FileNotFoundError(f"Required report artifact not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _mask_personal_value(value: Any, full_mask: bool = False) -> str:
    """Mask personal identifiers such as customer_id or customer_name for report samples."""
    if pd.isna(value):
        return ""
    text = str(value).strip()
    if not text or text.upper() in {"UNKNOWN", "NA", "<NA>"}:
        return text
    if not full_mask and text.endswith(".0") and text[:-2].isdigit():
        text = text[:-2]
    if full_mask or len(text) <= 2:
        return "***"
    return f"***{text[-2:]}"


def _compute_clean_metrics(
    clean_df: pd.DataFrame,
    raw_to_canonical: dict[str, str],
    profiling_raw: dict[str, Any],
) -> dict[str, Any]:
    """Compute post-cleaning metrics directly from sales_clean.csv."""
    clean_rows = int(len(clean_df))
    raw_col_names = [col_info["column"] for col_info in profiling_raw.get("columns", [])]

    mapped_nulls: dict[str, dict[str, Any]] = {}
    total_mapped_nulls = 0
    for raw_col in raw_col_names:
        canonical = raw_to_canonical.get(raw_col, raw_col.lower())
        if canonical in clean_df.columns:
            n_null = int(clean_df[canonical].isna().sum())
            pct = round((n_null / clean_rows) * 100, 4) if clean_rows > 0 else 0.0
        else:
            n_null = 0
            pct = 0.0
        total_mapped_nulls += n_null
        mapped_nulls[raw_col] = {
            "canonical_column": canonical,
            "null_count": n_null,
            "null_pct": pct,
        }

    total_mapped_cells = clean_rows * max(len(raw_col_names), 1)
    clean_completeness_pct = (
        round(((total_mapped_cells - total_mapped_nulls) / total_mapped_cells) * 100, 2)
        if total_mapped_cells > 0
        else 100.0
    )

    dedup_cols = [c for c in clean_df.columns if c != "source_row_id"]
    clean_exact_dups = int(clean_df.duplicated(subset=dedup_cols, keep="first").sum()) if clean_rows > 0 else 0

    qty = pd.to_numeric(clean_df["quantity"], errors="coerce") if "quantity" in clean_df.columns else pd.Series(dtype="float64")
    price = pd.to_numeric(clean_df["unit_price"], errors="coerce") if "unit_price" in clean_df.columns else pd.Series(dtype="float64")
    parsed_dates = pd.to_datetime(clean_df["order_date"], errors="coerce") if "order_date" in clean_df.columns else pd.Series(dtype="datetime64[ns]")

    is_return = clean_df["is_return_flag"] == 1 if "is_return_flag" in clean_df.columns else pd.Series(False, index=clean_df.index)
    sales_series = pd.to_numeric(clean_df["sales_amount"], errors="coerce") if "sales_amount" in clean_df.columns else pd.Series(dtype="float64")

    positive_sales = _sum_decimal(sales_series.loc[~is_return]) if clean_rows > 0 else Decimal("0.00")
    return_sales = _sum_decimal(sales_series.loc[is_return]) if clean_rows > 0 else Decimal("0.00")

    region_counts: dict[str, int] = {}
    if "region" in clean_df.columns:
        region_counts = {str(k): int(v) for k, v in clean_df["region"].value_counts(dropna=False).items()}

    return {
        "clean_row_count": clean_rows,
        "mapped_nulls": mapped_nulls,
        "total_mapped_nulls": total_mapped_nulls,
        "clean_completeness_pct": clean_completeness_pct,
        "clean_exact_dups": clean_exact_dups,
        "clean_negative_qty_count": int((qty < 0).sum()),
        "clean_negative_price_count": int((price < 0).sum()),
        "clean_zero_price_count": int((price == 0).sum()),
        "clean_bad_date_count": int(parsed_dates.isna().sum()),
        "clean_distinct_regions": int(clean_df["region"].nunique(dropna=True)) if "region" in clean_df.columns else 0,
        "clean_distinct_countries": int(clean_df["country"].nunique(dropna=True)) if "country" in clean_df.columns else 0,
        "clean_positive_sales": str(positive_sales),
        "clean_return_sales": str(return_sales),
        "clean_region_counts": region_counts,
    }


def _compute_dq_scorecard(
    profiling_raw: dict[str, Any],
    cleaning_summary: dict[str, Any],
    clean_metrics: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Calculate completeness, uniqueness, validity, and consistency % before vs after cleaning."""
    raw_rows = int(profiling_raw["row_count"])
    raw_cols = int(profiling_raw["column_count"])
    clean_rows = int(clean_metrics["clean_row_count"])

    total_raw_nulls = sum(int(col["null_count"]) for col in profiling_raw.get("columns", []))
    raw_cells = max(raw_rows * raw_cols, 1)
    comp_before = round(((raw_cells - total_raw_nulls) / raw_cells) * 100, 2)
    comp_after = float(clean_metrics["clean_completeness_pct"])

    raw_exact_dups = int(profiling_raw.get("duplicates", {}).get("exact_duplicate_rows_extra", 0))
    uniq_before = round(((raw_rows - raw_exact_dups) / raw_rows) * 100, 2) if raw_rows > 0 else 100.0
    uniq_after = (
        round(((clean_rows - clean_metrics["clean_exact_dups"]) / clean_rows) * 100, 2)
        if clean_rows > 0
        else 100.0
    )

    rejects_by_reason = cleaning_summary.get("rejects_by_reason", {})
    invalid_reasons = ("BAD_DATE", "FUTURE_DATE", "NULL_CRITICAL", "BAD_AMOUNT", "NEG_AMOUNT")
    raw_invalid_rows = sum(int(rejects_by_reason.get(r, {}).get("row_count", 0)) for r in invalid_reasons)
    val_before = round(((raw_rows - raw_invalid_rows) / raw_rows) * 100, 2) if raw_rows > 0 else 100.0
    clean_invalid_rows = (
        clean_metrics["clean_bad_date_count"]
        + clean_metrics["clean_negative_price_count"]
        + clean_metrics["clean_zero_price_count"]
    )
    val_after = round(((clean_rows - clean_invalid_rows) / clean_rows) * 100, 2) if clean_rows > 0 else 100.0

    unmapped_regions = int(cleaning_summary.get("unmapped_region_count", 0))
    cons_before = round(((raw_rows - unmapped_regions) / raw_rows) * 100, 2) if raw_rows > 0 else 100.0
    recompute_mismatches = int(cleaning_summary.get("recompute_mismatch_count", 0))
    cons_after = round(((clean_rows - recompute_mismatches) / clean_rows) * 100, 2) if clean_rows > 0 else 100.0

    return {
        "Completeness": {
            "before_pct": comp_before,
            "after_pct": comp_after,
            "delta_pct": round(comp_after - comp_before, 2),
            "formula": "Non-null cells / total cells across the 8 source-mapped columns",
        },
        "Uniqueness": {
            "before_pct": uniq_before,
            "after_pct": uniq_after,
            "delta_pct": round(uniq_after - uniq_before, 2),
            "formula": "(Rows - exact duplicate extra rows) / total rows",
        },
        "Validity": {
            "before_pct": val_before,
            "after_pct": val_after,
            "delta_pct": round(val_after - val_before, 2),
            "formula": "(Rows - invalid date/null/amount rows) / total rows",
        },
        "Consistency": {
            "before_pct": cons_before,
            "after_pct": cons_after,
            "delta_pct": round(cons_after - cons_before, 2),
            "formula": "Before: non-unmapped region rows / total rows; After: rows matching canonical region & recomputed sales",
        },
    }


def _generate_dq_charts(
    figures_dir: Path,
    profiling_raw: dict[str, Any],
    cleaning_summary: dict[str, Any],
    clean_metrics: dict[str, Any],
    scorecard: dict[str, dict[str, Any]],
) -> dict[str, str]:
    """Generate 4 data-quality PNG charts in reports/figures/."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#CCCCCC"})

    # 1. Null % by column (Before vs After)
    col_stats = profiling_raw.get("columns", [])
    cols = [c["column"] for c in col_stats]
    before_nulls = [float(c["null_pct"]) for c in col_stats]
    after_nulls = [float(clean_metrics["mapped_nulls"][col]["null_pct"]) for col in cols]

    fig, ax = plt.subplots(figsize=(9, 4.8))
    y_pos = list(range(len(cols)))
    height = 0.36
    ax.barh([y + height / 2 for y in y_pos], before_nulls, height=height, label="Before Cleaning", color="#D55E00")
    ax.barh([y - height / 2 for y in y_pos], after_nulls, height=height, label="After Cleaning", color="#009E73")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(cols)
    ax.invert_yaxis()
    ax.set_xlabel("Null Percentage (%)")
    ax.set_title("Null Percentage by Column (Before vs After Cleaning)")
    ax.set_xlim(0, max(max(before_nulls, default=1.0) * 1.18, 5.0))
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.legend(loc="lower right")
    for idx, val in enumerate(before_nulls):
        ax.text(val + 0.3, idx + height / 2, f"{val:.2f}%", va="center", fontsize=8.5)
    fig.tight_layout()
    null_chart_name = "null_percentage_by_column.png"
    fig.savefig(figures_dir / null_chart_name, dpi=150)
    plt.close(fig)

    # 2. Rejects by reason (row count and signed sales impact)
    rejects_by_reason = cleaning_summary.get("rejects_by_reason", {})
    reasons = list(rejects_by_reason.keys()) or ["NONE"]
    rej_counts = [int(rejects_by_reason[r]["row_count"]) for r in reasons] if rejects_by_reason else [0]
    rej_sales = [float(rejects_by_reason[r]["sales_amount"]) for r in reasons] if rejects_by_reason else [0.0]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2))
    bar_colors = ["#0072B2", "#E69F00", "#CC79A7", "#D55E00", "#56B4E9"][: len(reasons)]
    bars1 = ax1.bar(reasons, rej_counts, color=bar_colors)
    ax1.set_title("Quarantined Rows by Reject Reason")
    ax1.set_ylabel("Row Count")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars1, rej_counts):
        ax1.text(bar.get_x() + bar.get_width() / 2, val, f"{val:,}", ha="center", va="bottom", fontsize=9)
    ax1.set_ylim(0, max(rej_counts, default=1) * 1.18)

    bars2 = ax2.bar(reasons, rej_sales, color=bar_colors)
    ax2.axhline(0, color="#333333", linewidth=0.9)
    ax2.set_title("Quarantined Sales Impact by Reason")
    ax2.set_ylabel("Sales Amount")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    min_s, max_s = min(rej_sales + [0.0]), max(rej_sales + [0.0])
    pad = max(abs(max_s - min_s) * 0.2, 1000.0)
    ax2.set_ylim(min_s - pad, max_s + pad)
    for bar, val in zip(bars2, rej_sales):
        va = "bottom" if val >= 0 else "top"
        offset = pad * 0.06 if val >= 0 else -pad * 0.06
        ax2.text(bar.get_x() + bar.get_width() / 2, val + offset, f"{val:,.2f}", ha="center", va=va, fontsize=9)

    fig.tight_layout()
    rejects_chart_name = "rejects_by_reason.png"
    fig.savefig(figures_dir / rejects_chart_name, dpi=150)
    plt.close(fig)

    # 3. Sales before vs after cleaning + positive vs return split
    raw_sales = float(cleaning_summary["raw_total_sales"])
    clean_sales = float(cleaning_summary["clean_total_sales"])
    rej_total_sales = float(cleaning_summary["rejected_total_sales"])
    pos_sales = float(clean_metrics["clean_positive_sales"])
    ret_sales = float(clean_metrics["clean_return_sales"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4))
    stage_labels = ["Raw Baseline", "Clean Net", "Quarantined Net"]
    stage_vals = [raw_sales, clean_sales, rej_total_sales]
    stage_colors = ["#56B4E9", "#009E73", "#D55E00"]
    b_stage = ax1.bar(stage_labels, stage_vals, color=stage_colors)
    ax1.axhline(0, color="#333333", linewidth=0.8)
    ax1.set_title("Total Sales Bridge (Before vs After)")
    ax1.set_ylabel("Total Sales")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    max_stage = max(max(stage_vals), 1.0)
    ax1.set_ylim(min(stage_vals + [0]) - max_stage * 0.08, max_stage * 1.15)
    for bar, val in zip(b_stage, stage_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, max(val, 0), f"{val:,.2f}", ha="center", va="bottom", fontsize=8.5)

    split_labels = ["Positive Sales\n(is_return_flag=0)", "Returns / Credits\n(is_return_flag=1)"]
    split_vals = [pos_sales, ret_sales]
    b_split = ax2.bar(split_labels, split_vals, color=["#0072B2", "#E69F00"])
    ax2.axhline(0, color="#333333", linewidth=0.8)
    ax2.set_title("Clean Sales Composition")
    ax2.set_ylabel("Total Sales")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    span = max(pos_sales - ret_sales, 1.0)
    ax2.set_ylim(min(ret_sales, 0.0) - span * 0.14, max(pos_sales, 0.0) + span * 0.14)
    for bar, val in zip(b_split, split_vals):
        va = "bottom" if val >= 0 else "top"
        ax2.text(bar.get_x() + bar.get_width() / 2, val, f"{val:,.2f}", ha="center", va=va, fontsize=8.5)

    fig.tight_layout()
    sales_chart_name = "sales_before_vs_after.png"
    fig.savefig(figures_dir / sales_chart_name, dpi=150)
    plt.close(fig)

    # 4. DQ Scorecard chart
    dims = list(scorecard.keys())
    before_scores = [scorecard[d]["before_pct"] for d in dims]
    after_scores = [scorecard[d]["after_pct"] for d in dims]

    fig, ax = plt.subplots(figsize=(8.8, 4.4))
    x_pos = list(range(len(dims)))
    width = 0.35
    b1 = ax.bar([x - width / 2 for x in x_pos], before_scores, width=width, label="Before Cleaning", color="#D55E00")
    b2 = ax.bar([x + width / 2 for x in x_pos], after_scores, width=width, label="After Cleaning", color="#009E73")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(dims)
    ax.set_ylabel("Score (%)")
    min_score = min(before_scores + after_scores + [85.0])
    ax.set_ylim(max(0.0, min_score - 5.0), 104.0)
    ax.set_title("Data Quality Scorecard (Before vs After Cleaning)")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(loc="lower right")
    for bar, val in zip(b1, before_scores):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.25, f"{val:.2f}%", ha="center", va="bottom", fontsize=8.5)
    for bar, val in zip(b2, after_scores):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.25, f"{val:.2f}%", ha="center", va="bottom", fontsize=8.5)
    fig.tight_layout()
    scorecard_chart_name = "dq_scorecard.png"
    fig.savefig(figures_dir / scorecard_chart_name, dpi=150)
    plt.close(fig)

    return {
        "nulls": null_chart_name,
        "rejects": rejects_chart_name,
        "sales": sales_chart_name,
        "scorecard": scorecard_chart_name,
    }


def _format_masked_reject_examples(rejects_df: pd.DataFrame, reason: str, limit: int = 5) -> list[str]:
    """Render up to 5 masked example rows for a given reject_reason as a Markdown table."""
    subset = rejects_df[rejects_df["reject_reason"] == reason].head(limit).copy()
    if subset.empty:
        return ["_No rows rejected for this reason._", ""]

    if "customer_id" in subset.columns:
        subset["customer_id"] = subset["customer_id"].apply(lambda v: _mask_personal_value(v, full_mask=False))
    if "customer_name" in subset.columns:
        subset["customer_name"] = subset["customer_name"].apply(lambda v: _mask_personal_value(v, full_mask=True))

    display_cols = [
        c
        for c in (
            "source_row_id",
            "reject_reason",
            "order_id",
            "order_date",
            "product_id",
            "quantity",
            "unit_price",
            "sales_amount",
            "customer_id",
            "country",
        )
        if c in subset.columns
    ]
    lines = [
        "| " + " | ".join(display_cols) + " |",
        "|" + "|".join("---" for _ in display_cols) + "|",
    ]
    for _, row in subset[display_cols].iterrows():
        cells = []
        for col in display_cols:
            val = row[col]
            text = "" if pd.isna(val) else str(val).replace("|", "/")
            cells.append(f"`{text}`" if text != "" else "_null_")
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    return lines


def _render_dq_report_markdown(
    config: dict[str, Any],
    mapping: dict[str, Any],
    profiling_raw: dict[str, Any],
    baseline: dict[str, Any],
    cleaning_summary: dict[str, Any],
    clean_metrics: dict[str, Any],
    scorecard: dict[str, dict[str, Any]],
    rejects_df: pd.DataFrame,
    charts: dict[str, str],
) -> str:
    """Assemble the complete Phase 4 Data Quality Report markdown from verified artifacts."""
    raw_rows = int(profiling_raw["row_count"])
    clean_rows = int(cleaning_summary["clean_row_count"])
    rejected_rows = int(cleaning_summary["rejected_row_count"])

    raw_null_cells = sum(int(c["null_count"]) for c in profiling_raw.get("columns", []))
    raw_total_cells = raw_rows * int(profiling_raw["column_count"])
    raw_overall_null_pct = (raw_null_cells / raw_total_cells) * 100 if raw_total_cells > 0 else 0.0

    clean_mapped_nulls = int(clean_metrics["total_mapped_nulls"])
    clean_total_cells = clean_rows * int(profiling_raw["column_count"])
    clean_overall_null_pct = (clean_mapped_nulls / clean_total_cells) * 100 if clean_total_cells > 0 else 0.0

    num_sum = profiling_raw.get("numeric_summary", {})
    raw_neg_qty = int(num_sum.get("Quantity", {}).get("negative_count", 0))
    raw_neg_price = int(num_sum.get("UnitPrice", {}).get("negative_count", 0))
    raw_zero_price = int(num_sum.get("UnitPrice", {}).get("zero_count", 0))
    raw_dups = int(profiling_raw.get("duplicates", {}).get("exact_duplicate_rows_extra", 0))
    raw_bad_dates = sum(
        int(d.get("combined_unparseable_count", 0))
        for d in profiling_raw.get("date_summary", {}).values()
    )
    raw_countries = int(
        profiling_raw.get("categorical_summary", {}).get("Country", {}).get("distinct_count", 0)
    )

    clean_cfg = config.get("cleaning", {})
    reg_cfg = clean_cfg.get("region_normalization", {})
    imputed_counts = cleaning_summary.get("imputed_counts", {})
    imputed_cust = int(imputed_counts.get("customer_id", 0))
    imputed_cust_pct = (imputed_cust / raw_rows) * 100 if raw_rows > 0 else 0.0
    imputed_desc = int(imputed_counts.get("product_name", 0))
    unmapped_count = int(cleaning_summary.get("unmapped_region_count", 0))
    unmapped_vals = ", ".join(f"`{v}`" for v in cleaning_summary.get("unmapped_region_values", [])) or "None"
    returns_flagged = int(cleaning_summary.get("returns_flagged_count", 0))
    outliers_flagged = int(cleaning_summary.get("outliers_flagged_count", 0))
    source_name = cleaning_summary.get("source_file", baseline.get("source_file", "raw CSV"))

    lines: list[str] = [
        "# Data Quality Report",
        "",
        f"- **Source file**: `{cleaning_summary.get('source_file', baseline.get('source_file'))}` (`{cleaning_summary.get('encoding_used', baseline.get('encoding_used'))}`)",
        f"- **Report generated (UTC)**: `{datetime.now(timezone.utc).isoformat()}`",
        f"- **Cleaning run timestamp (UTC)**: `{cleaning_summary.get('generated_at_utc')}`",
        f"- **Bridge Identity (Rows)**: `{'PASS' if cleaning_summary['bridge_identity_rows_ok'] else 'FAIL'}` (`{raw_rows:,} = {clean_rows:,} + {rejected_rows:,}`)",
        f"- **Bridge Identity (Sales)**: `{'PASS' if cleaning_summary['bridge_identity_sales_ok'] else 'FAIL'}` (`{cleaning_summary['raw_total_sales']} = {cleaning_summary['clean_total_sales']} + ({cleaning_summary['rejected_total_sales']}) + {cleaning_summary['adjustments']}`)",
        "",
        "---",
        "",
        "## 1. Data Quality Scorecard",
        "",
        "| Dimension | Before (%) | After (%) | Change | Calculation Basis |",
        "|---|---:|---:|---:|---|",
    ]
    for dim, vals in scorecard.items():
        sign = "+" if vals["delta_pct"] >= 0 else ""
        lines.append(
            f"| **{dim}** | {vals['before_pct']:.2f}% | {vals['after_pct']:.2f}% | "
            f"{sign}{vals['delta_pct']:.2f} pp | {vals['formula']} |"
        )
    lines.extend(["", f"![Data Quality Scorecard](figures/{charts['scorecard']})", ""])

    lines.extend(
        [
            "---",
            "",
            "## 2. Before vs After Data Quality Metrics",
            "",
            "| Metric | Before (Raw CSV) | After (Clean CSV) | Notes |",
            "|---|---:|---:|---|",
            f"| Row count | {raw_rows:,} | {clean_rows:,} | {rejected_rows:,} rows quarantined (`100%` accounted for) |",
            f"| Overall null % ({int(profiling_raw['column_count'])} source-mapped columns) | {raw_overall_null_pct:.2f}% | {clean_overall_null_pct:.2f}% | Imputed `product_name` (`{imputed_desc:,}`) & `customer_id` (`{imputed_cust:,}`) |",
            f"| Exact duplicate extra rows | {raw_dups:,} | {clean_metrics['clean_exact_dups']:,} | Quarantined under `DUP_EXACT` |",
            f"| Negative `quantity` rows | {raw_neg_qty:,} | {clean_metrics['clean_negative_qty_count']:,} | Retained as returns (`is_return_flag = 1`) when `unit_price > 0` |",
            f"| Negative `unit_price` rows | {raw_neg_price:,} | {clean_metrics['clean_negative_price_count']:,} | Quarantined under `BAD_AMOUNT` |",
            f"| Zero `unit_price` rows | {raw_zero_price:,} | {clean_metrics['clean_zero_price_count']:,} | Quarantined under `BAD_AMOUNT` |",
            f"| Unparseable `order_date` rows | {raw_bad_dates:,} | {clean_metrics['clean_bad_date_count']:,} | All raw dates parsed via `{clean_cfg.get('date_formats', ['%m/%d/%Y %H:%M'])[0]}` |",
            f"| Distinct `country` / macro-`region` | {raw_countries:,} countries | {clean_metrics['clean_distinct_countries']:,} countries / {clean_metrics['clean_distinct_regions']:,} macro-regions | `{unmapped_count:,}` rows ({unmapped_vals}) mapped to `{reg_cfg.get('unknown_fallback', 'Unknown')}` |",
            f"| Flagged IQR sales outliers | — | {outliers_flagged:,} | Flag-only (`is_outlier_flag = 1`), zero rows dropped |",
            f"| Total net sales | {cleaning_summary['raw_total_sales']} | {cleaning_summary['clean_total_sales']} | Positive sales `{clean_metrics['clean_positive_sales']}` + returns `{clean_metrics['clean_return_sales']}` |",
            "",
            "### Column-Level Null Comparison (8 Source-Mapped Columns)",
            "",
            "| Raw Column | Canonical Column | Raw Nulls | Raw Null % | Clean Nulls | Clean Null % |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for col_info in profiling_raw.get("columns", []):
        raw_col = col_info["column"]
        clean_info = clean_metrics["mapped_nulls"][raw_col]
        lines.append(
            f"| `{raw_col}` | `{clean_info['canonical_column']}` | "
            f"{col_info['null_count']:,} | {col_info['null_pct']:.2f}% | "
            f"{clean_info['null_count']:,} | {clean_info['null_pct']:.2f}% |"
        )
    lines.extend(["", f"![Null Percentage by Column](figures/{charts['nulls']})", ""])

    lines.extend(
        [
            "---",
            "",
            "## 3. Sales & Row Bridge Verification",
            "",
            "| Stage | Row Count | Total Sales | Status |",
            "|---|---:|---:|---|",
            f"| Raw CSV (`baseline.json`) | {raw_rows:,} | {cleaning_summary['raw_total_sales']} | Baseline |",
            f"| Clean CSV (`sales_clean.csv`) | {clean_rows:,} | {cleaning_summary['clean_total_sales']} | Validated |",
            f"| Quarantine CSV (`rejects.csv`) | {rejected_rows:,} | {cleaning_summary['rejected_total_sales']} | Quarantined |",
            f"| Documented Adjustments | 0 | {cleaning_summary['adjustments']} | Rounding / recompute delta |",
            "",
            f"![Sales Before vs After Cleaning](figures/{charts['sales']})",
            "",
            "---",
            "",
            "## 4. Rejects by Reason & Masked Examples",
            "",
            "| Reject Reason | Rejected Rows | % of Raw Rows | Sales Value |",
            "|---|---:|---:|---:|",
        ]
    )
    rejects_by_reason = cleaning_summary.get("rejects_by_reason", {})
    for reason, stats in rejects_by_reason.items():
        cnt = int(stats["row_count"])
        pct = (cnt / raw_rows) * 100 if raw_rows > 0 else 0.0
        lines.append(f"| `{reason}` | {cnt:,} | {pct:.2f}% | {stats['sales_amount']} |")
    lines.extend(["", f"![Rejects by Reason](figures/{charts['rejects']})", ""])

    lines.append("### Sample Quarantined Rows (Up to 5 per Reason, Personal Data Masked)")
    lines.append("")
    if not rejects_by_reason:
        lines.append("_No rejected rows in quarantine._")
    else:
        for reason in rejects_by_reason:
            lines.append(f"#### `{reason}` (showing up to 5 examples; `customer_id` masked)")
            lines.append("")
            lines.extend(_format_masked_reject_examples(rejects_df, reason, limit=5))

    lines.extend(
        [
            "---",
            "",
            "## 5. Cleaning Rules & Configuration Applied",
            "",
            "| Rule Category | Config Key | Active Value | Behavior |",
            "|---|---|---|---|",
            f"| Date parsing | `cleaning.date_formats`, `dayfirst` | `{clean_cfg.get('date_formats')}`, `dayfirst={clean_cfg.get('dayfirst')}` | Rejects unparseable or `< {clean_cfg.get('min_valid_date')}` as `BAD_DATE`; future dates (`allow_future_dates={clean_cfg.get('allow_future_dates')}`) as `FUTURE_DATE` |",
            f"| Critical nulls | `cleaning.critical_columns` | `{clean_cfg.get('critical_columns')}` | Missing critical attributes quarantined as `NULL_CRITICAL` |",
            f"| Imputations | `cleaning.imputations` | `{clean_cfg.get('imputations')}` | Imputed non-critical attributes and missing taxonomy columns |",
            f"| Deduplication | `cleaning.business_key` | `{clean_cfg.get('business_key')}` | Exact full-row duplicates quarantined as `DUP_EXACT`; key conflicts as `DUP_KEY` |",
            f"| Negative / invalid amounts | `negative_amount_policy`, `reject_non_positive_unit_price` | `{clean_cfg.get('negative_amount_policy')}`, `reject_non_positive_unit_price={clean_cfg.get('reject_non_positive_unit_price')}` | `unit_price <= 0` or `quantity == 0` quarantined as `BAD_AMOUNT`; negative qty / `C`-prefixed orders flagged `is_return_flag = 1` |",
            f"| Outlier detection | `cleaning.outlier_detection` | `{clean_cfg.get('outlier_detection')}` | IQR (`1.5x`) for `n >= 4`, MAD Modified Z-score (`> 3.5`) for `n = 3`; flag-only (`is_outlier_flag`) |",
            f"| Region normalization | `region_normalization.canonical_regions` | `{len(reg_cfg.get('canonical_regions', []))} canonical regions`, fallback `{reg_cfg.get('unknown_fallback')}` | Mapped `{raw_countries}` countries via `column_mapping.yaml` (`{mapping.get('derived_defaults', {}).get('region_fallback_column')}`) and aliases |",
            "",
            "---",
            "",
            "## 6. Assumptions & Residual Risks",
            "",
            f"1. **Anonymous Customer Share (`{imputed_cust:,}` rows / `{imputed_cust_pct:.2f}%`)**: Missing `customer_id` rows were imputed to `\"UNKNOWN\"` rather than dropped, preserving revenue reconciliation. Customer-level metrics (`Unique Customers`, quartile analysis) must distinguish `\"UNKNOWN\"` from identified customers.",
            f"2. **Absent Product & Customer Taxonomy Columns**: Because `{source_name}` lacks `category`, `sub_category`, and `segment`, default placeholders (`\"General Retail\"`, `\"Unspecified\"`, `\"Unknown\"`) are assigned via `config/config.yaml`. Category drill-downs reflect single-category placeholders unless enriched externally.",
            f"3. **Absent `profit` Column**: `{source_name}` does not include cost or profit, so `Profit Margin %` remains inactive.",
            f"4. **Retained Returns (`{returns_flagged:,}` rows)**: Under `negative_amount_policy = {clean_cfg.get('negative_amount_policy')}`, returns/credit lines remain in clean data with `is_return_flag = 1` and negative `sales_amount` (`{clean_metrics['clean_return_sales']}`), so `Total Sales` represents **net** revenue.",
            f"5. **Unmapped Region (`{unmapped_count:,}` rows)**: Raw region values ({unmapped_vals}) mapped to `region = \"{reg_cfg.get('unknown_fallback', 'Unknown')}\"`. ",
            f"6. **Flagged Outliers (`{outliers_flagged:,}` rows)**: Wholesale/bulk line items exceeding `{clean_cfg.get('outlier_detection', {}).get('iqr_multiplier', 1.5)} * IQR` are flagged (`is_outlier_flag = 1`) and kept in clean sales so total revenue matches source baseline.",
        ]
    )

    return "\n".join(lines) + "\n"


def generate_dq_report(config_path: str | Path | None = None) -> Path:
    """Generate reports/data_quality_report.md and figures from real profiling & cleaning outputs."""
    config = load_config(config_path)
    mapping = load_column_mapping()
    paths_cfg = config.get("paths", {})

    profiling_raw = _load_json(resolve_path(paths_cfg.get("profiling_json_file", "reports/profiling_raw.json")))
    baseline = _load_json(resolve_path(paths_cfg.get("baseline_file", "reports/baseline.json")))
    cleaning_summary = _load_json(resolve_path(paths_cfg.get("cleaning_summary_file", "reports/cleaning_summary.json")))

    clean_path = resolve_path(paths_cfg.get("processed_file", "data/processed/sales_clean.csv"))
    rejects_path = resolve_path(paths_cfg.get("quarantine_file", "data/quarantine/rejects.csv"))
    if not clean_path.exists():
        raise FileNotFoundError(f"Cleaned CSV not found: {clean_path}. Run --stage clean first.")
    if not rejects_path.exists():
        raise FileNotFoundError(f"Quarantine CSV not found: {rejects_path}. Run --stage clean first.")

    str_dtypes = {"order_id": "string", "product_id": "string", "customer_id": "string"}
    clean_df = pd.read_csv(clean_path, dtype=str_dtypes, low_memory=False)
    rejects_df = pd.read_csv(rejects_path, dtype=str_dtypes, low_memory=False)

    clean_metrics = _compute_clean_metrics(
        clean_df=clean_df,
        raw_to_canonical=mapping.get("raw_to_canonical", {}),
        profiling_raw=profiling_raw,
    )
    if clean_metrics["clean_row_count"] != int(cleaning_summary["clean_row_count"]):
        raise ValueError(
            f"sales_clean.csv row count ({clean_metrics['clean_row_count']}) does not match "
            f"cleaning_summary.json ({cleaning_summary['clean_row_count']})."
        )

    scorecard = _compute_dq_scorecard(profiling_raw, cleaning_summary, clean_metrics)
    figures_dir = resolve_path(paths_cfg.get("figures_dir", "reports/figures"))
    charts = _generate_dq_charts(
        figures_dir=figures_dir,
        profiling_raw=profiling_raw,
        cleaning_summary=cleaning_summary,
        clean_metrics=clean_metrics,
        scorecard=scorecard,
    )

    report_md = _render_dq_report_markdown(
        config=config,
        mapping=mapping,
        profiling_raw=profiling_raw,
        baseline=baseline,
        cleaning_summary=cleaning_summary,
        clean_metrics=clean_metrics,
        scorecard=scorecard,
        rejects_df=rejects_df,
        charts=charts,
    )
    report_path = resolve_path(paths_cfg.get("dq_report_file", "reports/data_quality_report.md"))
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")
    logger.info("Data quality report generated at %s with %d figures", report_path, len(charts))
    return report_path


def main() -> None:
    """CLI entrypoint for profiling and DQ report generation."""
    parser = argparse.ArgumentParser(description="Profile raw retail dataset.")
    parser.add_argument("--config", default=None, help="Optional path to config.yaml")
    parser.add_argument(
        "--report",
        action="store_true",
        help="Generate Phase 4 Data Quality report and figures.",
    )
    args = parser.parse_args()
    if args.report:
        generate_dq_report(config_path=args.config)
        return
    run_profiling(config_path=args.config)


if __name__ == "__main__":
    main()
