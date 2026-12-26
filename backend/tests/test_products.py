
"""Unit tests for product analytics."""

from unittest.mock import MagicMock

import pytest

from backend.analytics.products import (
    get_product_summary,
    get_top_products_by_quantity,
    get_top_products_by_revenue,
)


def test_get_top_products_by_revenue():
    session = MagicMock()

    session.execute.return_value.all.return_value = [
        MagicMock(
            stockcode="85123A",
            description="WHITE HANGING HEART T-LIGHT HOLDER",
            total_revenue=25000.50,
            total_quantity=1200.0,
            transaction_count=150,
        ),
        MagicMock(
            stockcode="22423",
            description="REGENCY CAKESTAND 3 TIER",
            total_revenue=18000.00,
            total_quantity=500.0,
            transaction_count=90,
        ),
    ]

    result = get_top_products_by_revenue(session, limit=2)

    assert len(result) == 2
    assert result[0]["stockcode"] == "85123A"
    assert result[0]["total_revenue"] == 25000.50
    assert result[0]["transaction_count"] == 150
    assert result[1]["stockcode"] == "22423"

    session.execute.assert_called_once()


def test_get_top_products_by_quantity():
    session = MagicMock()

    session.execute.return_value.all.return_value = [
        MagicMock(
            stockcode="85123A",
            description="WHITE HANGING HEART T-LIGHT HOLDER",
            total_quantity=1200.0,
            total_revenue=25000.50,
            transaction_count=150,
        )
    ]

    result = get_top_products_by_quantity(session, limit=5)

    assert len(result) == 1
    assert result[0]["stockcode"] == "85123A"
    assert result[0]["total_quantity"] == 1200.0
    assert result[0]["total_revenue"] == 25000.50


def test_get_product_summary():
    session = MagicMock()

    session.execute.return_value.one_or_none.return_value = MagicMock(
        stockcode="85123A",
        description="WHITE HANGING HEART T-LIGHT HOLDER",
        total_quantity=1200.0,
        total_revenue=25000.50,
        transaction_count=150,
    )

    result = get_product_summary(session, "85123A")

    assert result is not None
    assert result["stockcode"] == "85123A"
    assert result["total_quantity"] == 1200.0
    assert result["total_revenue"] == 25000.50
    assert result["transaction_count"] == 150


def test_get_product_summary_not_found():
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = None

    result = get_product_summary(session, "UNKNOWN")

    assert result is None


def test_get_top_products_empty_database():
    session = MagicMock()
    session.execute.return_value.all.return_value = []

    result = get_top_products_by_revenue(session)

    assert result == []


@pytest.mark.parametrize(
    "function",
    [
        get_top_products_by_revenue,
        get_top_products_by_quantity,
    ],
)
def test_top_products_rejects_invalid_limit(function):
    session = MagicMock()

    with pytest.raises(ValueError):
        function(session, limit=0)

    with pytest.raises(ValueError):
        function(session, limit=-1)


def test_product_summary_rejects_empty_stockcode():
    session = MagicMock()

    with pytest.raises(ValueError):
        get_product_summary(session, "")

    with pytest.raises(ValueError):
        get_product_summary(session, "   ")

    session.execute.assert_not_called()
