"""Unit tests for customer analytics using mocked SQLAlchemy sessions."""

from unittest.mock import MagicMock

import pytest

from backend.analytics.customers import (
    get_customer_purchase_history,
    get_customer_summary,
    get_top_customers_by_revenue,
    search_customers,
)


def _mock_result_row(**kwargs):
    row = MagicMock()
    for key, value in kwargs.items():
        setattr(row, key, value)
    return row


def test_get_top_customers_by_revenue():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(
            customer_id="17850",
            total_recorded_amount=50000.00,
            transaction_count=500,
        ),
        _mock_result_row(
            customer_id="13085",
            total_recorded_amount=30000.00,
            transaction_count=300,
        ),
    ]

    result = get_top_customers_by_revenue(session, limit=2)

    assert len(result) == 2
    assert result[0] == {
        "customer_id": "17850",
        "total_recorded_amount": 50000.00,
        "transaction_count": 500,
        "rank": 1,
    }
    assert result[1]["customer_id"] == "13085"
    assert result[1]["rank"] == 2


def test_get_top_customers_rejects_invalid_limit():
    session = MagicMock()
    with pytest.raises(ValueError):
        get_top_customers_by_revenue(session, limit=0)
    with pytest.raises(ValueError):
        get_top_customers_by_revenue(session, limit=-1)


def test_get_top_customers_empty_database():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_top_customers_by_revenue(session)

    assert result == []


def test_get_customer_summary():
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = _mock_result_row(
        customer_id="17850",
        transaction_count=500,
        total_recorded_amount=50000.00,
        total_quantity=1000.0,
        unique_products=200,
        first_purchase_date=None,
        last_purchase_date=None,
        average_line_amount=100.00,
    )

    result = get_customer_summary(session, customer_id="17850")

    assert result is not None
    assert result["customer_id"] == "17850"
    assert result["transaction_count"] == 500
    assert result["total_recorded_amount"] == 50000.00
    assert result["total_quantity"] == 1000.0
    assert result["unique_products"] == 200
    assert result["average_line_amount"] == 100.00


def test_get_customer_summary_not_found():
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = None

    result = get_customer_summary(session, customer_id="UNKNOWN")

    assert result is None


def test_get_customer_summary_rejects_empty_customer_id():
    session = MagicMock()
    with pytest.raises(ValueError):
        get_customer_summary(session, customer_id="")
    with pytest.raises(ValueError):
        get_customer_summary(session, customer_id="   ")
    session.execute.assert_not_called()


def test_get_customer_purchase_history():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(
            year=2010,
            month=1,
            monthly_recorded_amount=5000.00,
            total_quantity=100.0,
            transaction_count=50,
        ),
        _mock_result_row(
            year=2010,
            month=2,
            monthly_recorded_amount=6000.00,
            total_quantity=120.0,
            transaction_count=60,
        ),
    ]

    result = get_customer_purchase_history(session, customer_id="17850")

    assert len(result) == 2
    assert result[0] == {
        "year": 2010,
        "month": 1,
        "period": "2010-01",
        "monthly_recorded_amount": 5000.00,
        "total_quantity": 100.0,
        "transaction_count": 50,
    }
    assert result[1]["period"] == "2010-02"


def test_get_customer_purchase_history_empty_database():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_customer_purchase_history(session, customer_id="17850")

    assert result == []


def test_get_customer_purchase_history_rejects_empty_customer_id():
    session = MagicMock()
    with pytest.raises(ValueError):
        get_customer_purchase_history(session, customer_id="")
    session.execute.assert_not_called()


def test_search_customers_exact_match():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(customer_id="17850", transaction_count=100),
    ]

    result = search_customers(session, customer_id="17850", exact_match=True)

    assert len(result) == 1
    assert result[0] == {"customer_id": "17850", "transaction_count": 100}


def test_search_customers_prefix_match():
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        _mock_result_row(customer_id="17850", transaction_count=100),
        _mock_result_row(customer_id="17851", transaction_count=50),
    ]

    result = search_customers(session, customer_id="178", exact_match=False)

    assert len(result) == 2


def test_search_customers_rejects_empty_id():
    session = MagicMock()
    with pytest.raises(ValueError):
        search_customers(session, customer_id="")
    with pytest.raises(ValueError):
        search_customers(session, customer_id="   ")
    session.execute.assert_not_called()


def test_search_customers_rejects_invalid_limit():
    session = MagicMock()
    with pytest.raises(ValueError):
        search_customers(session, customer_id="17850", limit=0)
