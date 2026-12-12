"""Unit tests for pandas cleaning rules, bridge identity, and idempotency."""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
from pandas.testing import assert_frame_equal

from src.cleaning import (
    add_derived_columns,
    clean_dataframe,
    deduplicate,
    handle_nulls,
    normalize_regions,
    standardize_columns,
    validate_amounts_and_returns,
    validate_dates,
)
from src.utils import load_column_mapping, load_config


def _base_config() -> dict:
    return load_config()


def _base_mapping() -> dict:
    return load_column_mapping()


def test_standardize_columns_maps_renames_and_trims() -> None:
    raw = pd.DataFrame(
        {
            "InvoiceNo": [" 536365 "],
            "StockCode": [" 85123A "],
            "Description": [" WHITE HANGING HEART "],
            "Quantity": [6],
            "InvoiceDate": ["12/1/2010 8:26"],
            "UnitPrice": [2.55],
            "CustomerID": [17850.0],
            "Country": [" United Kingdom "],
        }
    )
    out, rejects = standardize_columns(raw, _base_config(), _base_mapping())
    assert rejects.empty
    assert out.loc[0, "order_id"] == "536365"
    assert out.loc[0, "product_id"] == "85123A"
    assert out.loc[0, "customer_id"] == "17850"
    assert out.loc[0, "region"] == "United Kingdom"
    assert out.loc[0, "source_row_id"] == 1


def test_validate_dates_formats_bad_and_future() -> None:
    df = pd.DataFrame(
        {
            "order_id": ["1", "2", "3", "4", "5"],
            "order_date": [
                "12/1/2010 8:26",
                "2021-05-10",
                "not-a-date",
                "2001-01-01",
                pd.NA,
            ],
        }
    )
    clean, rejected = validate_dates(df, _base_config())
    # Null order_date is preserved for Step 3 NULL_CRITICAL; invalid/old -> BAD_DATE; none future
    assert list(clean["order_id"]) == ["1", "2", "5"]
    assert list(rejected["order_id"]) == ["3", "4"]
    assert list(rejected["reject_reason"]) == ["BAD_DATE", "BAD_DATE"]

    df_future = pd.DataFrame({"order_id": ["9"], "order_date": ["2099-01-01"]})
    clean_f, rejected_f = validate_dates(df_future, _base_config())
    assert clean_f.empty
    assert list(rejected_f["reject_reason"]) == ["FUTURE_DATE"]


def test_handle_nulls_critical_and_imputation() -> None:
    df = pd.DataFrame(
        {
            "order_id": ["100", None, "102"],
            "order_date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
            "product_id": ["P1", "P2", "P3"],
            "product_name": ["Widget", pd.NA, "Gadget"],
            "region": ["United Kingdom", "United Kingdom", ""],
            "customer_id": ["12345", "12346", pd.NA],
            "quantity": [2, 1, 3],
            "unit_price": [10.0, 5.0, 4.0],
        }
    )
    clean, rejected = handle_nulls(df, _base_config())
    assert list(clean["order_id"]) == ["100"]
    assert sorted(rejected["order_id"].fillna("MISSING").tolist()) == ["102", "MISSING"]
    assert set(rejected["reject_reason"]) == {"NULL_CRITICAL"}

    df_imp = pd.DataFrame(
        {
            "order_id": ["200"],
            "order_date": pd.to_datetime(["2020-01-01"]),
            "product_id": ["P1"],
            "product_name": [pd.NA],
            "region": ["United Kingdom"],
            "customer_id": [pd.NA],
            "quantity": [2],
            "unit_price": [10.0],
        }
    )
    clean_imp, rejects_imp = handle_nulls(df_imp, _base_config())
    assert rejects_imp.empty
    assert clean_imp.loc[0, "product_name"] == "Unknown Product"
    assert clean_imp.loc[0, "customer_id"] == "UNKNOWN"
    assert clean_imp.loc[0, "segment"] == "Unknown"


def test_deduplicate_exact_and_conflicting_key() -> None:
    cfg = _base_config()
    cfg["cleaning"]["business_key"] = ["order_id", "product_id"]

    df = pd.DataFrame(
        {
            "source_row_id": [1, 2, 3, 4],
            "order_id": ["O1", "O1", "O2", "O2"],
            "product_id": ["P1", "P1", "P2", "P2"],
            "order_date": pd.to_datetime(
                ["2021-01-01", "2021-01-01", "2021-01-02", "2021-01-05"]
            ),
            "customer_id": ["C1", "C1", pd.NA, "C2"],
            "quantity": [5, 5, 3, 4],
        }
    )
    clean, rejected = deduplicate(df, cfg)
    assert len(clean) == 2
    assert set(clean["source_row_id"]) == {1, 4}
    reasons = dict(zip(rejected["source_row_id"], rejected["reject_reason"]))
    assert reasons == {2: "DUP_EXACT", 3: "DUP_KEY"}


def test_validate_amounts_flag_as_return_and_bad_amount() -> None:
    cfg = _base_config()
    cfg["cleaning"]["negative_amount_policy"] = "flag_as_return"

    df = pd.DataFrame(
        {
            "order_id": ["536365", "C536379", "536366", "536367", "536368", "536369", "536370"],
            "quantity": [2, -1, 0, "bad", 3, 1, 500],
            "unit_price": [10.0, 20.0, 5.0, 5.0, 0.0, -10.0, 100.0],
        }
    )
    clean, rejected = validate_amounts_and_returns(df, cfg)
    assert list(clean["order_id"]) == ["536365", "C536379", "536370"]
    assert list(clean["is_return_flag"]) == [0, 1, 0]
    assert set(rejected["order_id"]) == {"536366", "536367", "536368", "536369"}
    assert set(rejected["reject_reason"]) == {"BAD_AMOUNT"}
    assert int(clean.loc[clean["order_id"] == "536370", "is_outlier_flag"].iloc[0]) == 1


def test_validate_amounts_reject_negative_policy() -> None:
    cfg = _base_config()
    cfg["cleaning"]["negative_amount_policy"] = "reject"

    df = pd.DataFrame(
        {
            "order_id": ["536365", "C536379"],
            "quantity": [2, -1],
            "unit_price": [10.0, 20.0],
        }
    )
    clean, rejected = validate_amounts_and_returns(df, cfg)
    assert list(clean["order_id"]) == ["536365"]
    assert list(rejected["order_id"]) == ["C536379"]
    assert list(rejected["reject_reason"]) == ["NEG_AMOUNT"]


def test_add_derived_columns_and_recompute_check() -> None:
    cfg = _base_config()
    df = pd.DataFrame(
        {
            "order_id": ["O1", "O1"],
            "order_date": pd.to_datetime(["2021-03-15 10:00", "2021-03-15 10:00"]),
            "quantity": [2, 3],
            "unit_price": [10.0, 5.0],
            "discount": [0.1, 0.0],
        }
    )
    derived, rejects = add_derived_columns(df, cfg, has_raw_sales_col=False)
    assert rejects.empty
    assert list(derived["sales_amount"]) == [18.0, 15.0]
    assert list(derived["order_line_no"]) == [1, 2]
    assert list(derived["year_month"]) == ["2021-03", "2021-03"]

    df_given = derived.copy()
    df_given.loc[0, "sales_amount"] = 999.0
    checked, _ = add_derived_columns(df_given, cfg, has_raw_sales_col=True)
    assert checked.attrs["recompute_mismatch_count"] == 1


def test_normalize_regions_aliases_and_unknown() -> None:
    df = pd.DataFrame({"region": ["united kingdom", "EIRE", "Germany", "Atlantis"]})
    clean, rejects = normalize_regions(df, _base_config())
    assert rejects.empty
    assert list(clean["region"]) == ["United Kingdom", "Europe", "Europe", "Unknown"]
    assert clean.attrs["unmapped_region_count"] == 1


def test_bridge_identity_holds() -> None:
    raw = pd.DataFrame(
        {
            "InvoiceNo": ["536365", "536365", "C536379", "536366", "536367", "536368", None],
            "StockCode": ["P1", "P1", "P2", "P3", "P4", "P5", "P6"],
            "Description": ["Item A", "Item A", "Item B", "Item C", "Item D", "Item E", "Item F"],
            "Quantity": [3, 3, -2, 1, 1, 2, 1],
            "InvoiceDate": [
                "12/1/2010 8:26",
                "12/1/2010 8:26",
                "12/1/2010 9:41",
                "bad-date",
                "12/1/2099 10:00",
                "12/2/2010 11:00",
                "12/2/2010 12:00",
            ],
            "UnitPrice": [0.125, 0.125, 10.0, 5.0, 8.0, 0.0, 4.0],
            "CustomerID": [17850.0, 17850.0, 17850.0, 13047.0, 13047.0, 13047.0, 13047.0],
            "Country": ["United Kingdom", "United Kingdom", "EIRE", "France", "France", "Germany", "France"],
        }
    )
    clean, rejected, summary = clean_dataframe(raw, _base_config(), _base_mapping())
    assert summary["raw_row_count"] == 7
    assert summary["clean_row_count"] + summary["rejected_row_count"] == summary["raw_row_count"]
    assert summary["bridge_identity_rows_ok"] is True
    assert summary["bridge_identity_sales_ok"] is True

    raw_sales = Decimal(summary["raw_total_sales"])
    clean_sales = Decimal(summary["clean_total_sales"])
    rej_sales = Decimal(summary["rejected_total_sales"])
    adj = Decimal(summary["adjustments"])
    assert raw_sales == clean_sales + rej_sales + adj
    assert len(clean) == 2
    assert len(rejected) == 5


def test_cleaning_idempotency() -> None:
    raw = pd.DataFrame(
        {
            "InvoiceNo": ["536365", "536365", "C536379", "536366"],
            "StockCode": ["P1", "P1", "P2", "P3"],
            "Description": ["Item A", "Item A", None, "Item C"],
            "Quantity": [2, 2, -1, 4],
            "InvoiceDate": ["12/1/2010 8:26", "12/1/2010 8:26", "12/1/2010 9:41", "bad"],
            "UnitPrice": [2.5, 2.5, 5.0, 3.0],
            "CustomerID": [17850.0, 17850.0, None, 13047.0],
            "Country": ["United Kingdom", "United Kingdom", "Germany", "France"],
        }
    )
    cfg = _base_config()
    mapping = _base_mapping()

    clean1, rej1, _ = clean_dataframe(raw, cfg, mapping)
    clean2, rej2, _ = clean_dataframe(raw, cfg, mapping)
    assert_frame_equal(clean1, clean2)
    assert_frame_equal(rej1, rej2)

    # Fixed-point idempotency: cleaning an already clean DataFrame yields 0 rejections and same output
    clean_again, rej_again, summary_again = clean_dataframe(clean1, cfg, mapping)
    assert rej_again.empty
    assert summary_again["rejected_row_count"] == 0
    assert_frame_equal(clean1.reset_index(drop=True), clean_again.reset_index(drop=True))
