"""Unit tests for duplicate and cancellation analytics using mocked sessions."""

from unittest.mock import MagicMock

import pytest

from backend.analytics.duplicates import (
    get_cancellation_summary,
    get_duplicate_invoice_summary,
    get_duplicate_transaction_candidates,
)


def _mock_result_row(**kwargs):
    row = MagicMock()
    for key, value in kwargs.items():
        setattr(row, key, value)
    return row


def test_get_duplicate_invoice_summary():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(
            invoice="C555524",
            line_count=5,
            recorded_amount=250.00,
        ),
        _mock_result_row(
            invoice="INV100",
            line_count=3,
            recorded_amount=150.00,
        ),
    ]

    result = get_duplicate_invoice_summary(session, min_occurrences=2)

    assert len(result) == 2
    assert result[0] == {
        "invoice": "C555524",
        "line_count": 5,
        "recorded_amount": 250.00,
    }
    assert result[1]["invoice"] == "INV100"
    session.execute.assert_called_once()


def test_get_duplicate_invoice_summary_rejects_invalid_min():
    session = MagicMock()
    with pytest.raises(ValueError):
        get_duplicate_invoice_summary(session, min_occurrences=1)
    with pytest.raises(ValueError):
        get_duplicate_invoice_summary(session, min_occurrences=0)


def test_get_duplicate_invoice_summary_empty():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_duplicate_invoice_summary(session)

    assert result == []


def test_get_duplicate_transaction_candidates():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(
            invoice="INV100",
            stockcode="85123A",
            description="WHITE HANGING HEART T-LIGHT HOLDER",
            quantity=2,
            invoicedate=None,
            price=2.55,
            customer_id="17850",
            country="United Kingdom",
            occurrence_count=2,
            is_candidate=True,
        ),
    ]

    result = get_duplicate_transaction_candidates(session)

    assert len(result) == 1
    assert result[0]["invoice"] == "INV100"
    assert result[0]["is_candidate"] is True
    assert result[0]["occurrence_count"] == 2


def test_get_duplicate_transaction_candidates_empty():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_duplicate_transaction_candidates(session)

    assert result == []


def test_get_cancellation_summary():
    session = MagicMock()
    session.execute.return_value.one.return_value = _mock_result_row(
        cancellation_candidate_count=100,
        cancellation_candidate_amount=-5000.00,
        affected_invoice_count=50,
    )
    session.execute.return_value.all.return_value = [
        _mock_result_row(
            year=2010,
            month=1,
            cancellation_amount=-2000.00,
            cancellation_count=40,
        ),
    ]

    result = get_cancellation_summary(session)

    assert result["cancellation_candidate_count"] == 100
    assert result["cancellation_candidate_amount"] == -5000.00
    assert result["affected_invoice_count"] == 50
    assert len(result["monthly_trends"]) == 1
    assert result["monthly_trends"][0]["period"] == "2010-01"
    assert result["monthly_trends"][0]["cancellation_amount"] == -2000.00


def test_get_cancellation_summary_empty():
    session = MagicMock()
    session.execute.return_value.one.return_value = _mock_result_row(
        cancellation_candidate_count=0,
        cancellation_candidate_amount=0.0,
        affected_invoice_count=0,
    )
    session.execute.return_value.all.return_value = []

    result = get_cancellation_summary(session)

    assert result["cancellation_candidate_count"] == 0
    assert result["cancellation_candidate_amount"] == 0.0
    assert result["affected_invoice_count"] == 0
    assert result["monthly_trends"] == []
