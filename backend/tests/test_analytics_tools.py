
from __future__ import annotations

from backend.analytics.analytics_tools import execute_analytics_operation


class FakeAnalyticsService:

    def get_revenue_summary(self):
        return {"total_revenue": 10000}

    def get_top_products_by_revenue(
        self, *, limit: int = 10, include_cancellations: bool = False
    ):
        return {"limit": limit}

    def get_monthly_sales_trends(self):
        return []

    def get_top_products_by_quantity(
        self, *, limit: int = 10, include_cancellations: bool = False
    ):
        return []

    def get_top_countries_by_revenue(
        self, *, limit: int = 10, include_cancellations: bool = False
    ):
        return []

    def get_top_customers_by_revenue(
        self, *, limit: int = 10, include_cancellations: bool = False
    ):
        return []

    def get_cancellation_summary(self):
        return {}


def test_successful_execution():
    service = FakeAnalyticsService()

    result = execute_analytics_operation(
        service,
        "revenue_summary"
    )

    assert result == {"total_revenue": 10000}


def test_unknown_operation():
    service = FakeAnalyticsService()

    result = execute_analytics_operation(
        service,
        "invalid_operation"
    )

    assert "error" in result


def test_unsupported_argument():
    service = FakeAnalyticsService()

    result = execute_analytics_operation(
        service,
        "revenue_summary",
        {"limit": 5}
    )

    assert "error" in result


def test_custom_argument():
    service = FakeAnalyticsService()

    result = execute_analytics_operation(
        service,
        "top_products_revenue",
        {"limit": 5}
    )

    assert result == {"limit": 5}


def test_invalid_argument_type():
    service = FakeAnalyticsService()

    result = execute_analytics_operation(
        service,
        "top_products_revenue",
        {"limit": "2026"}
    )

    assert "error" in result
