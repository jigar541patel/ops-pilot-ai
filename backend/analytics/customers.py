"""Customer purchase analytics."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database.models import Transaction
from .constants import (
    DEFAULT_INCLUDE_CANCELLATIONS,
    DEFAULT_TOP_LIMIT,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_NORMAL_SALE,
)


def _customer_base_filters(include_cancellations: bool):
    """Build shared filters for customer analytics.

    Excludes NULL customer IDs. Cancellation candidates are excluded by
    default but can be included explicitly.
    """
    filters = [Transaction.customer_id.is_not(None)]

    if not include_cancellations:
        filters.append(
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != TYPE_CANCELLATION_CANDIDATE,
            )
        )

    return filters


def get_top_customers_by_revenue(
    session: Session,
    *,
    limit: int = DEFAULT_TOP_LIMIT,
    include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
) -> list[dict]:
    """Rank customers by recorded sales amount.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    limit:
        Maximum number of customers to return. Must be greater than zero.
    include_cancellations:
        If True, cancellation-candidate rows are included. If False
        (default), they are excluded.

    Returns
    -------
    list[dict]
        Each entry has ``customer_id``, ``total_recorded_amount``,
        ``transaction_count``, and ``rank``.
    """
    if limit < 1:
        raise ValueError("limit must be greater than zero")

    total_amount = func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
        "total_recorded_amount"
    )

    statement = (
        select(
            Transaction.customer_id.label("customer_id"),
            total_amount,
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(*_customer_base_filters(include_cancellations))
        .group_by(Transaction.customer_id)
        .order_by(total_amount.desc())
        .limit(limit)
    )

    rows = session.execute(statement).all()

    return [
        {
            "customer_id": row.customer_id,
            "total_recorded_amount": float(row.total_recorded_amount or 0.0),
            "transaction_count": row.transaction_count,
            "rank": index + 1,
        }
        for index, row in enumerate(rows)
    ]


def get_customer_summary(
    session: Session,
    *,
    customer_id: str,
    include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
) -> dict | None:
    """Return a summary for a single customer.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    customer_id:
        Customer ID to summarize (exact match).
    include_cancellations:
        If True, cancellation-candidate rows are included. If False
        (default), they are excluded.

    Returns
    -------
    dict | None
        Summary dictionary with transaction count, recorded sales amount,
        total quantity, unique products, first/last purchase date, and
        average transaction-line amount. Returns None when no matching
        customer exists.
    """
    if not customer_id or not customer_id.strip():
        raise ValueError("customer_id must not be empty")

    customer_id = customer_id.strip()

    statement = (
        select(
            Transaction.customer_id.label("customer_id"),
            func.count(Transaction.id).label("transaction_count"),
            func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
                "total_recorded_amount"
            ),
            func.coalesce(func.sum(Transaction.quantity), 0.0).label(
                "total_quantity"
            ),
            func.count(func.distinct(Transaction.stockcode)).label(
                "unique_products"
            ),
            func.min(Transaction.invoicedate).label("first_purchase_date"),
            func.max(Transaction.invoicedate).label("last_purchase_date"),
            func.coalesce(func.avg(Transaction.line_amount), 0.0).label(
                "average_line_amount"
            ),
        )
        .where(
            Transaction.customer_id == customer_id,
            *_customer_base_filters(include_cancellations),
        )
        .group_by(Transaction.customer_id)
    )

    row = session.execute(statement).one_or_none()

    if row is None:
        return None

    return {
        "customer_id": row.customer_id,
        "transaction_count": row.transaction_count,
        "total_recorded_amount": float(row.total_recorded_amount or 0.0),
        "total_quantity": float(row.total_quantity or 0.0),
        "unique_products": row.unique_products,
        "first_purchase_date": row.first_purchase_date,
        "last_purchase_date": row.last_purchase_date,
        "average_line_amount": float(row.average_line_amount or 0.0),
    }


def get_customer_purchase_history(
    session: Session,
    *,
    customer_id: str,
    include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
) -> list[dict]:
    """Return monthly purchase history for a single customer.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    customer_id:
        Customer ID to summarize (exact match).
    include_cancellations:
        If True, cancellation-candidate rows are included. If False
        (default), they are excluded.

    Returns
    -------
    list[dict]
        Chronologically ordered list with ``year``, ``month``, ``period``,
        ``monthly_recorded_amount``, ``total_quantity``, and
        ``transaction_count``.
    """
    if not customer_id or not customer_id.strip():
        raise ValueError("customer_id must not be empty")

    customer_id = customer_id.strip()

    year_expr = func.extract("year", Transaction.invoicedate).label("year")
    month_expr = func.extract("month", Transaction.invoicedate).label("month")

    monthly_amount = func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
        "monthly_recorded_amount"
    )

    statement = (
        select(
            year_expr,
            month_expr,
            monthly_amount,
            func.coalesce(func.sum(Transaction.quantity), 0.0).label(
                "total_quantity"
            ),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(
            Transaction.customer_id == customer_id,
            Transaction.invoicedate.is_not(None),
            *_customer_base_filters(include_cancellations),
        )
        .group_by(year_expr, month_expr)
        .order_by(year_expr, month_expr)
    )

    rows = session.execute(statement).all()

    return [
        {
            "year": int(row.year),
            "month": int(row.month),
            "period": f"{int(row.year):04d}-{int(row.month):02d}",
            "monthly_recorded_amount": float(row.monthly_recorded_amount or 0.0),
            "total_quantity": float(row.total_quantity or 0.0),
            "transaction_count": row.transaction_count,
        }
        for row in rows
    ]


def search_customers(
    session: Session,
    *,
    customer_id: str,
    exact_match: bool = True,
    limit: int = 20,
) -> list[dict]:
    """Search for customers by ID.

    Customer IDs are treated as opaque string identifiers. Numeric-looking
    IDs are NOT cast to floating-point values.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    customer_id:
        Customer ID to search for.
    exact_match:
        If True (default), performs an exact case-sensitive match. If
        False, performs a case-insensitive prefix match.
    limit:
        Maximum number of results to return. Must be greater than zero.

    Returns
    -------
    list[dict]
        Each entry has ``customer_id`` and ``transaction_count``.
    """
    if not customer_id or not customer_id.strip():
        raise ValueError("customer_id must not be empty")

    customer_id = customer_id.strip()

    if limit < 1:
        raise ValueError("limit must be greater than zero")

    filters = [Transaction.customer_id.is_not(None)]

    if exact_match:
        filters.append(Transaction.customer_id == customer_id)
    else:
        filters.append(func.lower(Transaction.customer_id).like(
            f"{customer_id.lower()}%"
        ))

    statement = (
        select(
            Transaction.customer_id.label("customer_id"),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(*filters)
        .group_by(Transaction.customer_id)
        .order_by(func.count(Transaction.id).desc())
        .limit(limit)
    )

    rows = session.execute(statement).all()

    return [
        {
            "customer_id": row.customer_id,
            "transaction_count": row.transaction_count,
        }
        for row in rows
    ]
