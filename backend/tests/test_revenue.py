
"""Tests for revenue analytics."""

from unittest.mock import MagicMock

import pytest

from backend.analytics.revenue import (
    get_revenue_summary,
    get_sales_by_transaction_type,
)


def test_get_revenue_summary():
    session = MagicMock()

    mock_result = MagicMock()
    mock_result.total_recorded_amount = 15000.50
    mock_result.normal_sales_amount = 18000.00
    mock_result.cancellation_candidate_amount = -3000.00
    mock_result.total_transaction_lines = 100

    session.execute.return_value.one.return_value = mock_result

    result = get_revenue_summary(session)

    assert result["total_recorded_amount"] == 15000.50
    assert result["normal_sales_amount"] == 18000.00
    assert result["cancellation_candidate_amount"] == -3000.00
    assert result["total_transaction_lines"] == 100
    assert result["currency"] == "GBP"
    assert "not profit" in result["note"]

    session.execute.assert_called_once()


def test_get_sales_by_transaction_type():
    session = MagicMock()

    mock_rows = [
        MagicMock(
            transaction_type="NORMAL_SALE",
            transaction_count=80,
            total_amount=18000.00,
        ),
        MagicMock(
            transaction_type="CANCELLATION_CANDIDATE",
            transaction_count=15,
            total_amount=-3000.00,
        ),
        MagicMock(
            transaction_type="ZERO_PRICE_TRANSACTION",
            transaction_count=5,
            total_amount=0.00,
        ),
    ]

    session.execute.return_value.all.return_value = mock_rows

    result = get_sales_by_transaction_type(session)

    assert len(result) == 3

    assert result[0] == {
        "transaction_type": "NORMAL_SALE",
        "transaction_count": 80,
        "total_amount": 18000.00,
    }

    assert result[1]["transaction_type"] == "CANCELLATION_CANDIDATE"
    assert result[1]["total_amount"] == -3000.00

    assert result[2]["transaction_type"] == "ZERO_PRICE_TRANSACTION"
    assert result[2]["total_amount"] == 0.00

    session.execute.assert_called_once()


def test_get_sales_by_transaction_type_handles_null_type():
    session = MagicMock()

    mock_rows = [
        MagicMock(
            transaction_type=None,
            transaction_count=2,
            total_amount=100.00,
        )
    ]

    session.execute.return_value.all.return_value = mock_rows

    result = get_sales_by_transaction_type(session)

    assert result[0]["transaction_type"] == "UNCLASSIFIED"
    assert result[0]["transaction_count"] == 2
    assert result[0]["total_amount"] == 100.00


def test_get_revenue_summary_handles_empty_database():
    session = MagicMock()

    mock_result = MagicMock()
    mock_result.total_recorded_amount = 0.0
    mock_result.normal_sales_amount = 0.0
    mock_result.cancellation_candidate_amount = 0.0
    mock_result.total_transaction_lines = 0

    session.execute.return_value.one.return_value = mock_result

    result = get_revenue_summary(session)

    assert result["total_recorded_amount"] == 0.0
    assert result["normal_sales_amount"] == 0.0
    assert result["cancellation_candidate_amount"] == 0.0
    assert result["total_transaction_lines"] == 0
