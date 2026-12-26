"""Unit and integration tests for the analytics service layer."""

import os
from unittest.mock import MagicMock

import pytest
from sqlalchemy import func, or_, select

from backend.analytics.service import AnalyticsService
from backend.database.connection import get_session
from backend.database.models import Transaction


# ---------------------------------------------------------------------------
# Unit tests (mocked sessions)
# ---------------------------------------------------------------------------


def _mock_session():
    session = MagicMock()
    session.execute.return_value.all.return_value = []
    session.execute.return_value.one.return_value = MagicMock(
        total_recorded_amount=0.0,
        normal_sales_amount=0.0,
        cancellation_candidate_amount=0.0,
        total_transaction_lines=0,
    )
    session.execute.return_value.one_or_none.return_value = None
    return session


def test_service_revenue_summary():
    session = _mock_session()
    mock_result = MagicMock()
    mock_result.total_recorded_amount = 15000.50
    mock_result.normal_sales_amount = 18000.00
    mock_result.cancellation_candidate_amount = -3000.00
    mock_result.total_transaction_lines = 100
    session.execute.return_value.one.return_value = mock_result

    service = AnalyticsService(session)
    result = service.get_revenue_summary()

    assert result["total_recorded_amount"] == 15000.50
    assert result["normal_sales_amount"] == 18000.00
    assert result["cancellation_candidate_amount"] == -3000.00
    assert result["total_transaction_lines"] == 100


def test_service_sales_by_transaction_type():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            transaction_type="NORMAL_SALE",
            transaction_count=80,
            total_amount=18000.00,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_sales_by_transaction_type()

    assert len(result) == 1
    assert result[0]["transaction_type"] == "NORMAL_SALE"


def test_service_monthly_trends():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            year=2010,
            month=1,
            total_recorded_amount=5000.00,
            normal_sales_amount=5000.00,
            cancellation_candidate_amount=0.00,
            transaction_count=100,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_monthly_sales_trends()

    assert len(result) == 1
    assert result[0]["period"] == "2010-01"


def test_service_top_products_by_revenue():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            stockcode="85123A",
            description="WHITE HANGING HEART T-LIGHT HOLDER",
            total_revenue=25000.50,
            total_quantity=1200.0,
            transaction_count=150,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_top_products_by_revenue(limit=5)

    assert len(result) == 1
    assert result[0]["stockcode"] == "85123A"
    assert result[0]["total_revenue"] == 25000.50


def test_service_product_summary():
    session = _mock_session()
    mock_row = MagicMock(
        stockcode="85123A",
        description="WHITE HANGING HEART T-LIGHT HOLDER",
        total_quantity=1200.0,
        total_revenue=25000.50,
        transaction_count=150,
    )
    session.execute.return_value.one_or_none.return_value = mock_row

    service = AnalyticsService(session)
    result = service.get_product_summary(stockcode="85123A")

    assert result is not None
    assert result["stockcode"] == "85123A"


def test_service_product_summary_not_found():
    session = _mock_session()
    service = AnalyticsService(session)
    result = service.get_product_summary(stockcode="UNKNOWN")
    assert result is None


def test_service_top_countries_by_revenue():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            country="United Kingdom",
            total_recorded_amount=50000.00,
            transaction_count=500,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_top_countries_by_revenue(limit=5)

    assert len(result) == 1
    assert result[0]["country"] == "United Kingdom"
    assert result[0]["rank"] == 1


def test_service_country_summary():
    session = _mock_session()
    mock_row = MagicMock(
        country="United Kingdom",
        transaction_count=500,
        total_recorded_amount=50000.00,
        total_quantity=1000.0,
        unique_customers=200,
        average_line_amount=100.00,
    )
    session.execute.return_value.one_or_none.return_value = mock_row

    service = AnalyticsService(session)
    result = service.get_country_summary(country="United Kingdom")

    assert result is not None
    assert result["country"] == "United Kingdom"


def test_service_country_sales_trends():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            year=2010,
            month=1,
            normal_sales_amount=5000.00,
            cancellation_candidate_amount=0.00,
            transaction_count=100,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_country_sales_trends(country="United Kingdom")

    assert len(result) == 1
    assert result[0]["period"] == "2010-01"


def test_service_top_customers_by_revenue():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            customer_id="17850",
            total_recorded_amount=50000.00,
            transaction_count=500,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_top_customers_by_revenue(limit=5)

    assert len(result) == 1
    assert result[0]["customer_id"] == "17850"


def test_service_customer_summary():
    session = _mock_session()
    mock_row = MagicMock(
        customer_id="17850",
        transaction_count=500,
        total_recorded_amount=50000.00,
        total_quantity=1000.0,
        unique_products=200,
        first_purchase_date=None,
        last_purchase_date=None,
        average_line_amount=100.00,
    )
    session.execute.return_value.one_or_none.return_value = mock_row

    service = AnalyticsService(session)
    result = service.get_customer_summary(customer_id="17850")

    assert result is not None
    assert result["customer_id"] == "17850"


def test_service_customer_purchase_history():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            year=2010,
            month=1,
            monthly_recorded_amount=5000.00,
            total_quantity=100.0,
            transaction_count=50,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_customer_purchase_history(customer_id="17850")

    assert len(result) == 1
    assert result[0]["period"] == "2010-01"


def test_service_search_customers():
    session = _mock_session()
    mock_rows = [
        MagicMock(customer_id="17850", transaction_count=100),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.search_customers(customer_id="17850")

    assert len(result) == 1
    assert result[0]["customer_id"] == "17850"


def test_service_duplicate_invoice_summary():
    session = _mock_session()
    mock_rows = [
        MagicMock(
            invoice="C555524",
            line_count=5,
            recorded_amount=250.00,
        ),
    ]
    session.execute.return_value.all.return_value = mock_rows

    service = AnalyticsService(session)
    result = service.get_duplicate_invoice_summary(min_occurrences=2)

    assert len(result) == 1
    assert result[0]["invoice"] == "C555524"


def test_service_duplicate_transaction_candidates():
    session = _mock_session()
    session.execute.return_value.all.return_value = []

    service = AnalyticsService(session)
    result = service.get_duplicate_transaction_candidates()
    assert result == []


def test_service_cancellation_summary():
    session = _mock_session()
    session.execute.return_value.one.return_value = MagicMock(
        cancellation_candidate_count=100,
        cancellation_candidate_amount=-5000.00,
        affected_invoice_count=50,
    )
    session.execute.return_value.all.return_value = []

    service = AnalyticsService(session)
    result = service.get_cancellation_summary()

    assert result["cancellation_candidate_count"] == 100
    assert result["cancellation_candidate_amount"] == -5000.00
    assert result["affected_invoice_count"] == 50
    assert result["monthly_trends"] == []


# ---------------------------------------------------------------------------
# Integration tests (live PostgreSQL)
# ---------------------------------------------------------------------------


@pytest.fixture
def db_session():
    if os.getenv("RUN_DB_TESTS") != "1":
        pytest.skip("Set RUN_DB_TESTS=1 with a populated local database")
    session = get_session()
    try:
        yield session
    finally:
        session.close()


def test_service_revenue_matches_database(db_session):
    service = AnalyticsService(db_session)
    result = service.get_revenue_summary()

    expected_total = db_session.scalar(
        select(func.coalesce(func.sum(Transaction.line_amount), 0.0))
    )

    assert result["total_recorded_amount"] == pytest.approx(float(expected_total))
    assert result["total_transaction_lines"] == db_session.scalar(
        select(func.count(Transaction.id))
    )


def test_service_sales_by_transaction_type_matches_database(db_session):
    service = AnalyticsService(db_session)
    results = service.get_sales_by_transaction_type()

    for item in results:
        transaction_type = item["transaction_type"]

        if transaction_type == "UNCLASSIFIED":
            condition = Transaction.transaction_type.is_(None)
        else:
            condition = Transaction.transaction_type == transaction_type

        expected = db_session.execute(
            select(
                func.count(Transaction.id),
                func.coalesce(func.sum(Transaction.line_amount), 0.0),
            ).where(condition)
        ).one()

        assert item["transaction_count"] == expected[0]
        assert item["total_amount"] == pytest.approx(float(expected[1]))


def test_service_monthly_trends_match_database(db_session):
    service = AnalyticsService(db_session)
    actual = service.get_monthly_sales_trends()

    from sqlalchemy import case, extract

    year_expr = extract("year", Transaction.invoicedate).label("year")
    month_expr = extract("month", Transaction.invoicedate).label("month")

    statement = (
        select(
            year_expr,
            month_expr,
            func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
                "total_amount"
            ),
            func.coalesce(
                func.sum(
                    case(
                        (
                            Transaction.transaction_type == "NORMAL_SALE",
                            Transaction.line_amount,
                        ),
                        else_=0.0,
                    )
                ),
                0.0,
            ).label("normal_amount"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            Transaction.transaction_type
                            == "CANCELLATION_CANDIDATE",
                            Transaction.line_amount,
                        ),
                        else_=0.0,
                    )
                ),
                0.0,
            ).label("cancellation_amount"),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(Transaction.invoicedate.is_not(None))
        .group_by(year_expr, month_expr)
        .order_by(year_expr, month_expr)
    )

    expected = db_session.execute(statement).all()

    assert len(actual) == len(expected)

    for actual_row, expected_row in zip(actual, expected):
        assert actual_row["year"] == int(expected_row.year)
        assert actual_row["month"] == int(expected_row.month)
        assert actual_row["total_recorded_amount"] == pytest.approx(
            float(expected_row.total_amount)
        )
        assert actual_row["transaction_count"] == expected_row.transaction_count


def test_service_top_products_match_database(db_session):
    service = AnalyticsService(db_session)
    actual = service.get_top_products_by_revenue(limit=10)

    statement = (
        select(
            Transaction.stockcode,
            func.sum(Transaction.line_amount).label("total_revenue"),
        )
        .where(
            Transaction.stockcode.is_not(None),
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != "CANCELLATION_CANDIDATE",
            ),
        )
        .group_by(Transaction.stockcode)
        .order_by(func.sum(Transaction.line_amount).desc())
        .limit(10)
    )

    expected = db_session.execute(statement).all()

    assert len(actual) == len(expected)

    for actual_row, expected_row in zip(actual, expected):
        assert actual_row["stockcode"] == expected_row.stockcode
        assert actual_row["total_revenue"] == pytest.approx(
            float(expected_row.total_revenue or 0.0)
        )


def test_service_top_countries_match_database(db_session):
    service = AnalyticsService(db_session)
    actual = service.get_top_countries_by_revenue(limit=10)

    statement = (
        select(
            Transaction.country.label("country"),
            func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
                "total_amount"
            ),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(
            Transaction.country.is_not(None),
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != "CANCELLATION_CANDIDATE",
            ),
        )
        .group_by(Transaction.country)
        .order_by(func.sum(Transaction.line_amount).desc())
        .limit(10)
    )

    expected = db_session.execute(statement).all()

    assert len(actual) == len(expected)

    for actual_row, expected_row in zip(actual, expected):
        assert actual_row["country"] == expected_row.country
        assert actual_row["total_recorded_amount"] == pytest.approx(
            float(expected_row.total_amount or 0.0)
        )


def test_service_top_customers_match_database(db_session):
    service = AnalyticsService(db_session)
    actual = service.get_top_customers_by_revenue(limit=10)

    statement = (
        select(
            Transaction.customer_id.label("customer_id"),
            func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
                "total_amount"
            ),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(
            Transaction.customer_id.is_not(None),
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != "CANCELLATION_CANDIDATE",
            ),
        )
        .group_by(Transaction.customer_id)
        .order_by(func.sum(Transaction.line_amount).desc())
        .limit(10)
    )

    expected = db_session.execute(statement).all()

    assert len(actual) == len(expected)

    for actual_row, expected_row in zip(actual, expected):
        assert actual_row["customer_id"] == expected_row.customer_id
        assert actual_row["total_recorded_amount"] == pytest.approx(
            float(expected_row.total_amount or 0.0)
        )


def test_service_duplicate_invoice_summary_match_database(db_session):
    service = AnalyticsService(db_session)
    actual = service.get_duplicate_invoice_summary(min_occurrences=2)

    statement = (
        select(
            Transaction.invoice.label("invoice"),
            func.count(Transaction.id).label("line_count"),
            func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
                "recorded_amount"
            ),
        )
        .where(Transaction.invoice.is_not(None))
        .group_by(Transaction.invoice)
        .having(func.count(Transaction.id) >= 2)
        .order_by(func.count(Transaction.id).desc())
    )

    expected = db_session.execute(statement).all()

    # Compare as dicts keyed by invoice, since order among equal line_counts
    # is non-deterministic.
    actual_dict = {row["invoice"]: row for row in actual}
    expected_dict = {row.invoice: row for row in expected}

    assert set(actual_dict.keys()) == set(expected_dict.keys())

    for invoice in actual_dict:
        assert actual_dict[invoice]["line_count"] == expected_dict[invoice].line_count
        assert actual_dict[invoice]["recorded_amount"] == pytest.approx(
            float(expected_dict[invoice].recorded_amount or 0.0)
        )


def test_service_cancellation_summary_match_database(db_session):
    service = AnalyticsService(db_session)
    result = service.get_cancellation_summary()

    expected_count = db_session.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.transaction_type == "CANCELLATION_CANDIDATE"
        )
    )
    expected_amount = db_session.scalar(
        select(func.coalesce(func.sum(Transaction.line_amount), 0.0)).where(
            Transaction.transaction_type == "CANCELLATION_CANDIDATE"
        )
    )

    assert result["cancellation_candidate_count"] == expected_count
    assert result["cancellation_candidate_amount"] == pytest.approx(
        float(expected_amount or 0.0)
    )


def test_service_product_summary_match_database(db_session):
    service = AnalyticsService(db_session)
    stockcode = db_session.scalar(
        select(Transaction.stockcode)
        .where(Transaction.stockcode.is_not(None))
        .limit(1)
    )

    assert stockcode is not None

    actual = service.get_product_summary(
        stockcode=stockcode, include_cancellations=True
    )

    expected = db_session.execute(
        select(
            func.sum(Transaction.quantity),
            func.sum(Transaction.line_amount),
            func.count(Transaction.id),
        ).where(Transaction.stockcode == stockcode)
    ).one()

    assert actual is not None
    assert actual["stockcode"] == stockcode
    assert actual["total_quantity"] == pytest.approx(
        float(expected[0] or 0.0)
    )
    assert actual["total_revenue"] == pytest.approx(float(expected[1] or 0.0))
    assert actual["transaction_count"] == expected[2]


def test_service_country_summary_match_database(db_session):
    service = AnalyticsService(db_session)
    country = db_session.scalar(
        select(Transaction.country)
        .where(Transaction.country.is_not(None))
        .limit(1)
    )

    assert country is not None

    actual = service.get_country_summary(country=country)

    expected = db_session.execute(
        select(
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.line_amount), 0.0),
            func.coalesce(func.sum(Transaction.quantity), 0.0),
            func.count(func.distinct(Transaction.customer_id)),
            func.coalesce(func.avg(Transaction.line_amount), 0.0),
        ).where(
            Transaction.country == country,
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != "CANCELLATION_CANDIDATE",
            ),
        )
    ).one()

    assert actual is not None
    assert actual["country"] == country
    assert actual["transaction_count"] == expected[0]
    assert actual["total_recorded_amount"] == pytest.approx(float(expected[1]))
    assert actual["total_quantity"] == pytest.approx(float(expected[2]))
    assert actual["unique_customers"] == expected[3]
    assert actual["average_line_amount"] == pytest.approx(float(expected[4]))


def test_service_customer_summary_match_database(db_session):
    service = AnalyticsService(db_session)
    customer_id = db_session.scalar(
        select(Transaction.customer_id)
        .where(Transaction.customer_id.is_not(None))
        .limit(1)
    )

    assert customer_id is not None

    actual = service.get_customer_summary(customer_id=customer_id)

    expected = db_session.execute(
        select(
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.line_amount), 0.0),
            func.coalesce(func.sum(Transaction.quantity), 0.0),
            func.count(func.distinct(Transaction.stockcode)),
            func.min(Transaction.invoicedate),
            func.max(Transaction.invoicedate),
            func.coalesce(func.avg(Transaction.line_amount), 0.0),
        ).where(
            Transaction.customer_id == customer_id,
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != "CANCELLATION_CANDIDATE",
            ),
        )
    ).one()

    assert actual is not None
    assert actual["customer_id"] == customer_id
    assert actual["transaction_count"] == expected[0]
    assert actual["total_recorded_amount"] == pytest.approx(float(expected[1]))
    assert actual["total_quantity"] == pytest.approx(float(expected[2]))
    assert actual["unique_products"] == expected[3]
    assert actual["first_purchase_date"] == expected[4]
    assert actual["last_purchase_date"] == expected[5]
    assert actual["average_line_amount"] == pytest.approx(float(expected[6]))


def test_service_customer_purchase_history_match_database(db_session):
    service = AnalyticsService(db_session)
    customer_id = db_session.scalar(
        select(Transaction.customer_id)
        .where(
            Transaction.customer_id.is_not(None),
            Transaction.invoicedate.is_not(None),
        )
        .limit(1)
    )

    assert customer_id is not None

    actual = service.get_customer_purchase_history(customer_id=customer_id)

    from sqlalchemy import extract

    year_expr = extract("year", Transaction.invoicedate).label("year")
    month_expr = extract("month", Transaction.invoicedate).label("month")
    monthly_amount = func.coalesce(func.sum(Transaction.line_amount), 0.0)

    statement = (
        select(
            year_expr,
            month_expr,
            monthly_amount.label("monthly_amount"),
            func.coalesce(func.sum(Transaction.quantity), 0.0).label(
                "total_quantity"
            ),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(
            Transaction.customer_id == customer_id,
            Transaction.invoicedate.is_not(None),
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != "CANCELLATION_CANDIDATE",
            ),
        )
        .group_by(year_expr, month_expr)
        .order_by(year_expr, month_expr)
    )

    expected = db_session.execute(statement).all()

    assert len(actual) == len(expected)

    for actual_row, expected_row in zip(actual, expected):
        assert actual_row["year"] == int(expected_row.year)
        assert actual_row["month"] == int(expected_row.month)
        assert actual_row["monthly_recorded_amount"] == pytest.approx(
            float(expected_row.monthly_amount)
        )
        assert actual_row["transaction_count"] == expected_row.transaction_count


def test_service_country_sales_trends_match_database(db_session):
    service = AnalyticsService(db_session)
    country = db_session.scalar(
        select(Transaction.country)
        .where(Transaction.country.is_not(None))
        .limit(1)
    )

    assert country is not None

    actual = service.get_country_sales_trends(country=country)

    from sqlalchemy import case, extract

    year_expr = extract("year", Transaction.invoicedate).label("year")
    month_expr = extract("month", Transaction.invoicedate).label("month")

    normal_amount = func.coalesce(
        func.sum(
            case(
                (
                    Transaction.transaction_type == "NORMAL_SALE",
                    Transaction.line_amount,
                ),
                else_=0.0,
            )
        ),
        0.0,
    )
    cancellation_amount = func.coalesce(
        func.sum(
            case(
                (
                    Transaction.transaction_type == "CANCELLATION_CANDIDATE",
                    Transaction.line_amount,
                ),
                else_=0.0,
            )
        ),
        0.0,
    )

    statement = (
        select(
            year_expr,
            month_expr,
            normal_amount.label("normal_amount"),
            cancellation_amount.label("cancellation_amount"),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(
            Transaction.country == country,
            Transaction.invoicedate.is_not(None),
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != "CANCELLATION_CANDIDATE",
            ),
        )
        .group_by(year_expr, month_expr)
        .order_by(year_expr, month_expr)
    )

    expected = db_session.execute(statement).all()

    assert len(actual) == len(expected)

    for actual_row, expected_row in zip(actual, expected):
        assert actual_row["year"] == int(expected_row.year)
        assert actual_row["month"] == int(expected_row.month)
        assert actual_row["period"] == (
            f"{int(expected_row.year):04d}-{int(expected_row.month):02d}"
        )
        assert actual_row["normal_sales_amount"] == pytest.approx(
            float(expected_row.normal_amount)
        )
        assert actual_row["cancellation_candidate_amount"] == pytest.approx(
            float(expected_row.cancellation_amount)
        )
        assert actual_row["transaction_count"] == expected_row.transaction_count


def test_service_search_customers_exact_match(db_session):
    service = AnalyticsService(db_session)
    customer_id = db_session.scalar(
        select(Transaction.customer_id)
        .where(Transaction.customer_id.is_not(None))
        .limit(1)
    )

    assert customer_id is not None

    actual = service.search_customers(customer_id=customer_id, exact_match=True)

    assert len(actual) >= 1
    assert any(row["customer_id"] == customer_id for row in actual)


def test_service_search_customers_prefix_match(db_session):
    service = AnalyticsService(db_session)
    customer_id = db_session.scalar(
        select(Transaction.customer_id)
        .where(Transaction.customer_id.is_not(None))
        .limit(1)
    )

    assert customer_id is not None

    prefix = customer_id[:3] if len(customer_id) >= 3 else customer_id
    actual = service.search_customers(
        customer_id=prefix, exact_match=False
    )

    assert len(actual) >= 1
    assert all(
        row["customer_id"].lower().startswith(prefix.lower()) for row in actual
    )


def test_service_customer_purchase_history_rejects_empty_customer_id(db_session):
    service = AnalyticsService(db_session)
    with pytest.raises(ValueError):
        service.get_customer_purchase_history(customer_id="")


def test_service_top_products_rejects_invalid_limit(db_session):
    service = AnalyticsService(db_session)
    with pytest.raises(ValueError):
        service.get_top_products_by_revenue(limit=0)
