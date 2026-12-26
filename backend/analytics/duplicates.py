"""Duplicate and cancellation analytics.

Repeated invoice IDs are normal in retail datasets because one invoice can
contain multiple product lines. This module never classifies repeated invoice
numbers as duplicate transactions automatically. Results are labeled as
candidates, not confirmed duplicates.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database.models import Transaction
from .constants import (
    DEFAULT_INCLUDE_CANCELLATIONS,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_NORMAL_SALE,
)


def get_duplicate_invoice_summary(
    session: Session,
    *,
    min_occurrences: int = 2,
) -> list[dict]:
    """Identify invoice IDs appearing multiple times.

    Multiple transaction lines under the same invoice are expected in retail
    datasets (one invoice can contain many product lines). This function
    simply reports which invoice IDs have more than one line, without
    classifying them as erroneous.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.
    min_occurrences:
        Minimum number of lines an invoice must have to be included.
        Must be greater than or equal to 2.

    Returns
    -------
    list[dict]
        Each entry has ``invoice``, ``line_count``, and ``recorded_amount``.
    """
    if min_occurrences < 2:
        raise ValueError("min_occurrences must be greater than or equal to 2")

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
        .having(func.count(Transaction.id) >= min_occurrences)
        .order_by(func.count(Transaction.id).desc())
    )

    rows = session.execute(statement).all()

    return [
        {
            "invoice": row.invoice,
            "line_count": row.line_count,
            "recorded_amount": float(row.recorded_amount or 0.0),
        }
        for row in rows
    ]


def get_duplicate_transaction_candidates(
    session: Session,
) -> list[dict]:
    """Identify potentially duplicate transaction rows.

    Groups rows by all original transaction fields (invoice, stockcode,
    description, quantity, invoicedate, price, customer_id, country) and
    reports groups with more than one row. Results are clearly labeled as
    candidates, not confirmed duplicates, because identical-looking lines may
    represent legitimate repeated purchases.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.

    Returns
    -------
    list[dict]
        Each entry has ``invoice``, ``stockcode``, ``description``,
        ``quantity``, ``invoicedate``, ``price``, ``customer_id``,
        ``country``, ``occurrence_count``, and ``is_candidate`` (always
        True).
    """
    statement = (
        select(
            Transaction.invoice.label("invoice"),
            Transaction.stockcode.label("stockcode"),
            Transaction.description.label("description"),
            Transaction.quantity.label("quantity"),
            Transaction.invoicedate.label("invoicedate"),
            Transaction.price.label("price"),
            Transaction.customer_id.label("customer_id"),
            Transaction.country.label("country"),
            func.count(Transaction.id).label("occurrence_count"),
        )
        .group_by(
            Transaction.invoice,
            Transaction.stockcode,
            Transaction.description,
            Transaction.quantity,
            Transaction.invoicedate,
            Transaction.price,
            Transaction.customer_id,
            Transaction.country,
        )
        .having(func.count(Transaction.id) > 1)
        .order_by(func.count(Transaction.id).desc())
    )

    rows = session.execute(statement).all()

    return [
        {
            "invoice": row.invoice,
            "stockcode": row.stockcode,
            "description": row.description,
            "quantity": float(row.quantity or 0.0),
            "invoicedate": row.invoicedate,
            "price": float(row.price or 0.0),
            "customer_id": row.customer_id,
            "country": row.country,
            "occurrence_count": row.occurrence_count,
            "is_candidate": True,
        }
        for row in rows
    ]


def get_cancellation_summary(
    session: Session,
) -> dict:
    """Return cancellation candidate statistics.

    Cancellation candidates are identified by the existing ingestion
    classifier (invoice prefix ``C``). They are treated as candidates, not
    confirmed ground truth.

    Parameters
    ----------
    session:
        SQLAlchemy session bound to the persisted ``transactions`` table.

    Returns
    -------
    dict
        Dictionary with ``cancellation_candidate_count``,
        ``cancellation_candidate_amount``, ``affected_invoice_count``, and
        ``monthly_trends`` (chronologically ordered list of
        ``year``, ``month``, ``period``, ``cancellation_amount``,
        ``cancellation_count``).
    """
    cancellation_filters = [
        Transaction.invoicedate.is_not(None),
        Transaction.transaction_type == TYPE_CANCELLATION_CANDIDATE,
    ]

    # Overall cancellation candidate stats.
    summary_statement = select(
        func.count(Transaction.id).label("cancellation_candidate_count"),
        func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
            "cancellation_candidate_amount"
        ),
        func.count(func.distinct(Transaction.invoice)).label(
            "affected_invoice_count"
        ),
    ).where(*cancellation_filters)

    summary_row = session.execute(summary_statement).one()

    # Monthly cancellation trends.
    year_expr = func.extract("year", Transaction.invoicedate).label("year")
    month_expr = func.extract("month", Transaction.invoicedate).label("month")

    monthly_statement = (
        select(
            year_expr,
            month_expr,
            func.coalesce(func.sum(Transaction.line_amount), 0.0).label(
                "cancellation_amount"
            ),
            func.count(Transaction.id).label("cancellation_count"),
        )
        .where(*cancellation_filters)
        .group_by(year_expr, month_expr)
        .order_by(year_expr, month_expr)
    )

    monthly_rows = session.execute(monthly_statement).all()

    return {
        "cancellation_candidate_count": summary_row.cancellation_candidate_count,
        "cancellation_candidate_amount": float(
            summary_row.cancellation_candidate_amount or 0.0
        ),
        "affected_invoice_count": summary_row.affected_invoice_count,
        "monthly_trends": [
            {
                "year": int(row.year),
                "month": int(row.month),
                "period": f"{int(row.year):04d}-{int(row.month):02d}",
                "cancellation_amount": float(
                    row.cancellation_amount or 0.0
                ),
                "cancellation_count": row.cancellation_count,
            }
            for row in monthly_rows
        ],
    }
