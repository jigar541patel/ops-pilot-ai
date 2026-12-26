"""Unit tests for country analytics using mocked SQLAlchemy sessions."""

from unittest.mock import MagicMock

import pytest

from backend.analytics.countries import (
    get_country_sales_trends,
    get_country_summary,
    get_top_countries_by_revenue,
)


def _mock_result_row(**kwargs):
    row = MagicMock()
    for key, value in kwargs.items():
        setattr(row, key, value)
    return row


def test_get_top_countries_by_revenue():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(
            country="United Kingdom",
            total_recorded_amount=50000.00,
            transaction_count=500,
        ),
        _mock_result_row(
            country="Germany",
            total_recorded_amount=30000.00,
            transaction_count=300,
        ),
    ]

    result = get_top_countries_by_revenue(session, limit=2)

    assert len(result) == 2
    assert result[0] == {
        "country": "United Kingdom",
        "total_recorded_amount": 50000.00,
        "transaction_count": 500,
        "rank": 1,
    }
    assert result[1]["country"] == "Germany"
    assert result[1]["rank"] == 2
    session.execute.assert_called_once()


def test_get_top_countries_rejects_invalid_limit():
    session = MagicMock()
    with pytest.raises(ValueError):
        get_top_countries_by_revenue(session, limit=0)
    with pytest.raises(ValueError):
        get_top_countries_by_revenue(session, limit=-1)


def test_get_top_countries_empty_database():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_top_countries_by_revenue(session)

    assert result == []


def test_get_country_summary():
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = _mock_result_row(
        country="United Kingdom",
        transaction_count=500,
        total_recorded_amount=50000.00,
        total_quantity=1000.0,
        unique_customers=200,
        average_line_amount=100.00,
    )

    result = get_country_summary(session, country="United Kingdom")

    assert result is not None
    assert result["country"] == "United Kingdom"
    assert result["transaction_count"] == 500
    assert result["total_recorded_amount"] == 50000.00
    assert result["total_quantity"] == 1000.0
    assert result["unique_customers"] == 200
    assert result["average_line_amount"] == 100.00


def test_get_country_summary_not_found():
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = None

    result = get_country_summary(session, country="Unknown")

    assert result is None


def test_get_country_summary_rejects_empty_country():
    session = MagicMock()
    with pytest.raises(ValueError):
        get_country_summary(session, country="")
    with pytest.raises(ValueError):
        get_country_summary(session, country="   ")
    session.execute.assert_not_called()


def test_get_country_sales_trends():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(
            year=2010,
            month=1,
            normal_sales_amount=5000.00,
            cancellation_candidate_amount=-500.00,
            transaction_count=100,
        ),
        _mock_result_row(
            year=2010,
            month=2,
            normal_sales_amount=6000.00,
            cancellation_candidate_amount=0.00,
            transaction_count=120,
        ),
    ]

    result = get_country_sales_trends(session, country="United Kingdom")

    assert len(result) == 2
    assert result[0] == {
        "year": 2010,
        "month": 1,
        "period": "2010-01",
        "normal_sales_amount": 5000.00,
        "cancellation_candidate_amount": -500.00,
        "transaction_count": 100,
    }
    assert result[1]["period"] == "2010-02"
    assert result[1]["transaction_count"] == 120


def test_get_country_sales_trends_empty_database():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_country_sales_trends(session, country="United Kingdom")

    assert result == []


def test_get_country_sales_trends_rejects_empty_country():
    session = MagicMock()
    with pytest.raises(ValueError):
        get_country_sales_trends(session, country="")
    session.execute.assert_not_called()
