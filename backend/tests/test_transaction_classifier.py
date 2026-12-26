"""Tests for the transaction classifier module."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.ingestion.transaction_classifier import (
    TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_NORMAL_SALE,
    TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    TYPE_UNCLASSIFIED,
    TYPE_ZERO_PRICE_TRANSACTION,
    classify_transactions,
    classification_summary,
)

BASE_COLUMNS = [
    "invoice",
    "stockcode",
    "description",
    "quantity",
    "price",
    "invoicedate",
    "customer_id",
    "country",
]


def _df(rows):
    return pd.DataFrame(rows, columns=BASE_COLUMNS)


def test_normal_sale():
    df = _df(
        [
            ["INV001", "SC1", "Widget", 2, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "transaction_type"] == TYPE_NORMAL_SALE


def test_cancellation_candidate_invoice_prefix_c():
    df = _df(
        [
            ["C001", "SC1", "Widget", 2, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "is_cancellation_candidate"] == True
    assert out.loc[0, "transaction_type"] == TYPE_CANCELLATION_CANDIDATE


def test_negative_price_is_accounting_adjustment():
    df = _df(
        [
            ["INV002", "SC1", "Widget", 2, -5.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "is_accounting_adjustment_candidate"] == True
    assert out.loc[0, "transaction_type"] == TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE


def test_bad_debt_description_is_accounting_adjustment():
    df = _df(
        [
            ["INV003", "SC1", "Adjust bad debt", 1, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "is_accounting_adjustment_candidate"] == True


def test_negative_quantity_zero_price_non_cancellation_is_operational():
    df = _df(
        [
            ["INV004", "SC1", "damaged goods", -2, 0.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "is_operational_adjustment_candidate"] == True
    assert out.loc[0, "transaction_type"] == TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE


def test_negative_quantity_zero_price_cancellation_not_operational():
    df = _df(
        [
            ["C002", "SC1", "damaged goods", -2, 0.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "is_cancellation_candidate"] == True
    assert out.loc[0, "is_operational_adjustment_candidate"] == False


def test_zero_price_not_negative_quantity_is_zero_price_transaction():
    df = _df(
        [
            ["INV005", "SC1", "freebie", 3, 0.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "transaction_type"] == TYPE_ZERO_PRICE_TRANSACTION


def test_negative_quantity_nonzero_price_is_normal_sale():
    df = _df(
        [
            ["INV006", "SC1", "return with price", -1, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    # Negative qty but price != 0 -> not operational, not cancellation -> normal sale
    assert out.loc[0, "transaction_type"] == TYPE_NORMAL_SALE


def test_overlapping_indicators_recorded_separately():
    """Negative price + C invoice -> accounting takes precedence but all booleans set."""
    df = _df(
        [
            ["C003", "SC1", "bad debt", -1, -5.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert out.loc[0, "is_cancellation_candidate"] == True
    assert out.loc[0, "is_accounting_adjustment_candidate"] == True
    assert out.loc[0, "transaction_type"] == TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE


def test_classification_reason_populated():
    df = _df(
        [
            ["INV007", "SC1", "Widget", 2, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    assert "classification_reason" in out.columns
    assert isinstance(out.loc[0, "classification_reason"], str)
    assert len(out.loc[0, "classification_reason"]) > 0


def test_original_fields_preserved():
    df = _df(
        [
            ["INV008", "SC1", "Widget", 2, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    for col in BASE_COLUMNS:
        assert col in out.columns
    assert out.loc[0, "invoice"] == "INV008"


def test_classification_summary_shape():
    df = _df(
        [
            ["INV001", "SC1", "Widget", 2, 10.0, "2010-01-01", "C1", "UK"],
            ["C001", "SC1", "Widget", 2, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    out = classify_transactions(df)
    summary = classification_summary(out)
    assert summary["total_rows"] == 2
    assert "by_type" in summary
    assert summary["cancellation_candidate_rows"] == 1


def test_input_not_modified():
    df = _df(
        [
            ["INV001", "SC1", "Widget", 2, 10.0, "2010-01-01", "C1", "UK"],
        ]
    )
    before = df.copy()
    classify_transactions(df)
    pd.testing.assert_frame_equal(df, before)
