"""Tests for the data cleaner module."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.ingestion.data_cleaner import clean_data


def _df():
    return pd.DataFrame(
        {
            "invoice": ["INV1 ", " INV2", "INV3"],
            "stockcode": ["SC1", "SC2", "SC3"],
            "description": ["Widget ", None, "Gadget"],
            "quantity": [2, -1, 0],
            "price": [10.0, 0.0, 5.0],
            "invoicedate": pd.to_datetime(["2010-01-01", "2010-01-02", "2010-01-03"]),
            "customer_id": [1.0, None, 3.0],
            "country": ["UK", "UK", None],
        }
    )


def test_returns_copy_input_unchanged():
    df = _df()
    before = df.copy()
    clean_data(df)
    pd.testing.assert_frame_equal(df, before)


def test_whitespace_stripped_nulls_preserved():
    cleaned, report = clean_data(_df())
    assert cleaned.loc[0, "invoice"] == "INV1"
    assert cleaned.loc[1, "invoice"] == "INV2"
    assert pd.isna(cleaned.loc[1, "description"])
    assert pd.isna(cleaned.loc[2, "country"])


def test_invoice_and_stockcode_remain_strings():
    cleaned, _ = clean_data(_df())
    assert cleaned["invoice"].dtype == "string"
    assert cleaned["stockcode"].dtype == "string"


def test_missing_customer_id_not_removed_or_imputed():
    df = _df()
    # Count missing customer ids before and after.
    before_missing = int(df["customer_id"].isna().sum())
    cleaned, report = clean_data(df)
    after_missing = int(cleaned["customer_id"].isna().sum())
    assert after_missing == before_missing
    # No fake identifier: check no 'UNKNOWN' style fill introduced.
    assert cleaned["customer_id"].dropna().isin([1.0, 3.0]).all()


def test_negative_quantity_and_negative_price_not_removed():
    df = _df()
    cleaned, _ = clean_data(df)
    assert len(cleaned) == len(df)  # nothing dropped (no fully blank rows)
    assert (cleaned["quantity"] < 0).any()


def test_line_amount_derived():
    cleaned, report = clean_data(_df())
    assert "line_amount" in cleaned.columns
    assert cleaned.loc[0, "line_amount"] == 20.0  # 2 * 10
    assert cleaned.loc[1, "line_amount"] == 0.0  # -1 * 0 == 0
    assert any("line_amount" in t for t in report.transformations)


def test_negative_quantity_times_zero_price_remains_zero():
    cleaned, _ = clean_data(_df())
    assert cleaned.loc[1, "line_amount"] == 0.0


def test_invoice_date_year_month_derived():
    cleaned, _ = clean_data(_df())
    assert "invoice_date" in cleaned.columns
    assert "invoice_year" in cleaned.columns
    assert "invoice_month" in cleaned.columns
    assert cleaned.loc[0, "invoice_year"] == 2010
    assert cleaned.loc[0, "invoice_month"] == 1


def test_fully_blank_row_removed():
    df = pd.DataFrame(
        {
            "invoice": ["INV1", None],
            "stockcode": ["SC1", None],
            "description": ["W", None],
            "quantity": [1, None],
            "price": [1.0, None],
            "invoicedate": [pd.NaT, pd.NaT],
            "customer_id": [None, None],
            "country": [None, None],
        }
    )
    cleaned, report = clean_data(df)
    assert len(cleaned) == 1
    assert report.rows_dropped == 1


def test_report_documents_transformations():
    _, report = clean_data(_df())
    assert len(report.transformations) > 0
    assert report.input_row_count == report.output_row_count == 3


def test_source_traceability_columns_added_if_missing():
    df = pd.DataFrame(
        {
            "invoice": ["INV1"],
            "stockcode": ["SC1"],
            "description": ["W"],
            "quantity": [1],
            "price": [1.0],
            "invoicedate": pd.to_datetime(["2010-01-01"]),
            "customer_id": [1.0],
            "country": ["UK"],
        }
    )
    cleaned, report = clean_data(df)
    assert "source_sheet" in cleaned.columns
    assert "source_row" in cleaned.columns
    assert any("source traceability" in w.lower() for w in report.warnings)
