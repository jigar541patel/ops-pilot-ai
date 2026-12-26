"""Country-wise sales analytics."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..database.models import Transaction
from .constants import (
    DEFAULT_INCLUDE_CANCELLATIONS,
    DEFAULT_TOP_LIMIT,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_NORMAL_SALE,
)


def _country_filters(include_cancellations: bool):
    """Build shared filters for country analytics.

    Groups are computed only for rows with a non-null country. Cancellation
    candidates are excluded by default but can be included explicitly.
    """
    filters = [Transaction.country.is_not(None)]

    if not include_cancellations:
        filters.append(
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != TYPE_CANCELLATION_CANDIDATE,
            )
        )

    return filters


def get_top_countries_by_revenue(
    session: Session,
    *,
    limit: int = DEFAULT_TOP_LIMIT,
    include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
) -> list[dict]:
    """Rank countries by recorded sales amount.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    limit:
        Maximum number of countries to return. Must be greater than zero.
    include_cancellations:
        If True, cancellation-candidate rows are included in the ranking.
        If False (default), they are excluded.

    Returns
    -------
    list[dict]
        Each entry has ``country``, ``total_recorded_amount``,
        ``transaction_count``, and ``rank``.
    """
    if limit < 1:
        raise ValueError("limit must be greater than zero")

    total_amount = func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
        "total_recorded_amount"
    )

    statement = (
        select(
            Transaction.country.label("country"),
            total_amount,
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(*_country_filters(include_cancellations))
        .group_by(Transaction.country)
        .order_by(total_amount.desc())
        .limit(limit)
    )

    rows = session.execute(statement).all()

    return [
        {
            "country": row.country,
            "total_recorded_amount": float(row.total_recorded_amount or 0.0),
            "transaction_count": row.transaction_count,
            "rank": index + 1,
        }
        for index, row in enumerate(rows)
    ]


def get_country_summary(
    session: Session,
    *,
    country: str,
    include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
) -> dict | None:
    """Return a summary for a single country.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    country:
        Country name to summarize (exact match).
    include_cancellations:
        If True, cancellation-candidate rows are included. If False
        (default), they are excluded.

    Returns
    -------
    dict | None
        Summary dictionary with transaction count, recorded sales amount,
        total quantity, unique customers, and average transaction-line
        amount. Returns None when no matching country exists.
    """
    if not country or not country.strip():
        raise ValueError("country must not be empty")

    country = country.strip()

    statement = (
        select(
            Transaction.country.label("country"),
            func.count(Transaction.id).label("transaction_count"),
            func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
                "total_recorded_amount"
            ),
            func.coalesce(func.sum(Transaction.quantity), 0.0).label(
                "total_quantity"
            ),
            func.count(func.distinct(Transaction.customer_id)).label(
                "unique_customers"
            ),
            func.coalesce(func.avg(Transaction.line_amount), 0.0).label(
                "average_line_amount"
            ),
        )
        .where(
            Transaction.country == country,
            *_country_filters(include_cancellations),
        )
        .group_by(Transaction.country)
    )

    row = session.execute(statement).one_or_none()

    if row is None:
        return None

    return {
        "country": row.country,
        "transaction_count": row.transaction_count,
        "total_recorded_amount": float(row.total_recorded_amount or 0.0),
        "total_quantity": float(row.total_quantity or 0.0),
        "unique_customers": row.unique_customers,
        "average_line_amount": float(row.average_line_amount or 0.0),
    }


def get_country_sales_trends(
    session: Session,
    *,
    country: str,
    include_cancellations: bool = DEFAULT_INCLUDE_CANCELLATIONS,
) -> list[dict]:
    """Return monthly sales trends for a single country.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    country:
        Country name to summarize (exact match).
    include_cancellations:
        If True, cancellation-candidate rows are included. If False
        (default), they are excluded.

    Returns
    -------
    list[dict]
        Chronologically ordered list with ``year``, ``month``, ``period``,
        ``normal_sales_amount``, ``cancellation_candidate_amount``, and
        ``transaction_count``.
    """
    if not country or not country.strip():
        raise ValueError("country must not be empty")

    country = country.strip()

    year_expr = func.extract("year", Transaction.invoicedate).label("year")
    month_expr = func.extract("month", Transaction.invoicedate).label("month")

    normal_sales_amount = func.coalesce(
        func.sum(
            case(
                (
                    Transaction.transaction_type == TYPE_NORMAL_SALE,
                    Transaction.line_amount,
                ),
                else_=0.0,
            )
        ),
        0.0,
    ).label("normal_sales_amount")

    cancellation_amount = func.coalesce(
        func.sum(
            case(
                (
                    Transaction.transaction_type == TYPE_CANCELLATION_CANDIDATE,
                    Transaction.line_amount,
                ),
                else_=0.0,
            )
        ),
        0.0,
    ).label("cancellation_candidate_amount")

    statement = (
        select(
            year_expr,
            month_expr,
            normal_sales_amount,
            cancellation_amount,
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(
            Transaction.country == country,
            Transaction.invoicedate.is_not(None),
            *_country_filters(include_cancellations),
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
            "normal_sales_amount": float(row.normal_sales_amount or 0.0),
            "cancellation_candidate_amount": float(
                row.cancellation_candidate_amount or 0.0
            ),
            "transaction_count": row.transaction_count,
        }
        for row in rows
    ]
