"""Tests for the data validator module."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.ingestion.data_validator import ValidationSummary, validate_dataframe


def _df():
    return pd.DataFrame(
        {
            "invoice": ["INV1", "INV2", "INV3"],
            "stockcode": ["SC1", "SC2", "SC3"],
            "description": ["W", "G", None],
            "quantity": [2, -1, 3],
            "invoicedate": pd.to_datetime(["2010-01-01", "2010-01-02", "2010-01-03"]),
            "price": [10.0, 20.0, 30.0],
            "customer_id": [1.0, None, 3.0],
            "country": ["UK", "UK", "UK"],
        }
    )


def test_valid_passes():
    df = _df()
    summary = validate_dataframe(df)
    assert summary.passed is True
    assert summary.errors == []
    assert summary.row_count == 3


def test_missing_required_column_errors():
    df = _df().drop(columns=["price"])
    summary = validate_dataframe(df)
    assert summary.passed is False
    assert any("price" in e for e in summary.errors)


def test_missing_mandatory_value_errors():
    df = _df()
    df.loc[0, "invoice"] = None
    summary = validate_dataframe(df)
    assert summary.passed is False
    assert any("invoice" in e and "null" in e for e in summary.errors)


def test_optional_field_missing_is_warning_not_error():
    df = _df()
    # description already has None; customer_id has None.
    summary = validate_dataframe(df)
    # Optional missing values should not make it fail.
    assert summary.passed is True
    assert any("description" in w or "customer_id" in w for w in summary.warnings)


def test_row_count_preserved_check():
    df = _df()
    summary = validate_dataframe(df, expected_row_count=3)
    assert summary.passed is True
    assert any("row_count" in k for k in summary.checks)


def test_row_count_mismatch_errors():
    df = _df()
    summary = validate_dataframe(df, expected_row_count=100)
    assert summary.passed is False
    assert any("mismatch" in e for e in summary.errors)


def test_checks_contain_passed_entries():
    df = _df()
    summary = validate_dataframe(df)
    assert any(v.startswith("PASSED") for v in summary.checks.values())
