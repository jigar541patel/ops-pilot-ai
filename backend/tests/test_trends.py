
"""Unit tests for monthly sales trend analytics."""

from unittest.mock import MagicMock

from backend.analytics.trends import get_monthly_sales_trends


def test_get_monthly_sales_trends():
    session = MagicMock()

    mock_rows = [
        MagicMock(
            year=2009,
            month=12,
            total_recorded_amount=2500.50,
            normal_sales_amount=3000.50,
            cancellation_candidate_amount=-500.00,
            transaction_count=100,
        ),
        MagicMock(
            year=2010,
            month=1,
            total_recorded_amount=4200.00,
            normal_sales_amount=4200.00,
            cancellation_candidate_amount=0.00,
            transaction_count=150,
        ),
    ]

    session.execute.return_value.all.return_value = mock_rows

    result = get_monthly_sales_trends(session)

    assert len(result) == 2

    assert result[0] == {
        "year": 2009,
        "month": 12,
        "period": "2009-12",
        "total_recorded_amount": 2500.50,
        "normal_sales_amount": 3000.50,
        "cancellation_candidate_amount": -500.00,
        "transaction_count": 100,
    }

    assert result[1]["period"] == "2010-01"
    assert result[1]["transaction_count"] == 150

    session.execute.assert_called_once()


def test_get_monthly_sales_trends_empty_database():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_monthly_sales_trends(session)

    assert result == []
    session.execute.assert_called_once()
