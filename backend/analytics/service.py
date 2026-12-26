"""Unified service layer over all analytics modules.

Exposes every analytics function through consistent methods that accept a
SQLAlchemy Session and return structured Python dictionaries/lists.

No LLM, LangGraph, or RAG dependencies are used.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from . import countries, customers, duplicates, products, revenue, trends
from .constants import (
    DEFAULT_INCLUDE_CANCELLATIONS,
    DEFAULT_SEARCH_LIMIT,
    DEFAULT_TOP_LIMIT,
)


class AnalyticsService:
    """Read-only analytics service over the persisted transactions table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Revenue
    # ------------------------------------------------------------------
    def get_revenue_summary(self) -> dict:
        """Return revenue totals and transaction counts."""
        return revenue.get_revenue_summary(self._session)

    def get_sales_by_transaction_type(self) -> list[dict]:
        """Return transaction counts and amounts by transaction type."""
        return revenue.get_sales_by_transaction_type(self._session)

    # ------------------------------------------------------------------
    # Trends
    # ------------------------------------------------------------------
    def get_monthly_sales_trends(self) -> list[dict]:
        """Return chronological monthly sales trends."""
        return trends.get_monthly_sales_trends(self._session)

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------
    def get_top_products_by_revenue(
        self,
        *,
        limit: int = DEFAULT_TOP_LIMIT,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> list[dict]:
        """Return products ranked by recorded sales amount."""
        return products.get_top_products_by_revenue(
            self._session,
            limit=limit,
            include_cancellations=include_cancellations,
        )

    def get_top_products_by_quantity(
        self,
        *,
        limit: int = DEFAULT_TOP_LIMIT,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> list[dict]:
        """Return products ranked by recorded quantity."""
        return products.get_top_products_by_quantity(
            self._session,
            limit=limit,
            include_cancellations=include_cancellations,
        )

    def get_product_summary(
        self,
        *,
        stockcode: str,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> Optional[dict]:
        """Return summary for a single product."""
        return products.get_product_summary(
            self._session,
            stockcode=stockcode,
            include_cancellations=include_cancellations,
        )

    # ------------------------------------------------------------------
    # Countries
    # ------------------------------------------------------------------
    def get_top_countries_by_revenue(
        self,
        *,
        limit: int = DEFAULT_TOP_LIMIT,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> list[dict]:
        """Return countries ranked by recorded sales amount."""
        return countries.get_top_countries_by_revenue(
            self._session,
            limit=limit,
            include_cancellations=include_cancellations,
        )

    def get_country_summary(
        self,
        *,
        country: str,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> Optional[dict]:
        """Return summary for a single country."""
        return countries.get_country_summary(
            self._session,
            country=country,
            include_cancellations=include_cancellations,
        )

    def get_country_sales_trends(
        self,
        *,
        country: str,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> list[dict]:
        """Return monthly sales trends for a single country."""
        return countries.get_country_sales_trends(
            self._session,
            country=country,
            include_cancellations=include_cancellations,
        )

    # ------------------------------------------------------------------
    # Customers
    # ------------------------------------------------------------------
    def get_top_customers_by_revenue(
        self,
        *,
        limit: int = DEFAULT_TOP_LIMIT,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> list[dict]:
        """Return customers ranked by recorded sales amount."""
        return customers.get_top_customers_by_revenue(
            self._session,
            limit=limit,
            include_cancellations=include_cancellations,
        )

    def get_customer_summary(
        self,
        *,
        customer_id: str,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> Optional[dict]:
        """Return summary for a single customer."""
        return customers.get_customer_summary(
            self._session,
            customer_id=customer_id,
            include_cancellations=include_cancellations,
        )

    def get_customer_purchase_history(
        self,
        *,
        customer_id: str,
        include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
    ) -> list[dict]:
        """Return monthly purchase history for a single customer."""
        return customers.get_customer_purchase_history(
            self._session,
            customer_id=customer_id,
            include_cancellations=include_cancellations,
        )

    def search_customers(
        self,
        *,
        customer_id: str,
        exact_match: bool = True,
        limit: int = DEFAULT_SEARCH_LIMIT,
    ) -> list[dict]:
        """Search for customers by ID."""
        return customers.search_customers(
            self._session,
            customer_id=customer_id,
            exact_match=exact_match,
            limit=limit,
        )

    # ------------------------------------------------------------------
    # Duplicates / cancellations
    # ------------------------------------------------------------------
    def get_duplicate_invoice_summary(
        self,
        *,
        min_occurrences: int = 2,
    ) -> list[dict]:
        """Return invoices with multiple transaction lines."""
        return duplicates.get_duplicate_invoice_summary(
            self._session,
            min_occurrences=min_occurrences,
        )

    def get_duplicate_transaction_candidates(self) -> list[dict]:
        """Return potentially duplicate transaction rows as candidates."""
        return duplicates.get_duplicate_transaction_candidates(self._session)

    def get_cancellation_summary(self) -> dict:
        """Return cancellation candidate statistics."""
        return duplicates.get_cancellation_summary(self._session)
