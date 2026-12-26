
"""Product-level business analytics."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database.models import Transaction

CANCELLATION_CANDIDATE = "CANCELLATION_CANDIDATE"


def _product_filters(include_cancellations: bool):
    """Build shared product analytics filters."""

    filters = [
        Transaction.stockcode.is_not(None),
    ]

    if not include_cancellations:
        filters.append(
            or_(
                Transaction.transaction_type.is_(None),
                Transaction.transaction_type != CANCELLATION_CANDIDATE,
            )
        )

    return filters


def get_top_products_by_revenue(
    session: Session,
    limit: int = 10,
    include_cancellations: bool = False,
) -> list[dict]:
    """Return products ranked by recorded sales amount."""

    if limit < 1:
        raise ValueError("limit must be greater than zero")

    statement = (
        select(
            Transaction.stockcode,
            func.max(Transaction.description).label("description"),
            func.sum(Transaction.line_amount).label("total_revenue"),
            func.sum(Transaction.quantity).label("total_quantity"),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(*_product_filters(include_cancellations))
        .group_by(Transaction.stockcode)
        .order_by(func.sum(Transaction.line_amount).desc())
        .limit(limit)
    )

    rows = session.execute(statement).all()

    return [
        {
            "stockcode": row.stockcode,
            "description": row.description,
            "total_revenue": float(row.total_revenue or 0.0),
            "total_quantity": float(row.total_quantity or 0.0),
            "transaction_count": row.transaction_count,
        }
        for row in rows
    ]


def get_top_products_by_quantity(
    session: Session,
    limit: int = 10,
    include_cancellations: bool = False,
) -> list[dict]:
    """Return products ranked by net recorded quantity."""

    if limit < 1:
        raise ValueError("limit must be greater than zero")

    statement = (
        select(
            Transaction.stockcode,
            func.max(Transaction.description).label("description"),
            func.sum(Transaction.quantity).label("total_quantity"),
            func.sum(Transaction.line_amount).label("total_revenue"),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(*_product_filters(include_cancellations))
        .group_by(Transaction.stockcode)
        .order_by(func.sum(Transaction.quantity).desc())
        .limit(limit)
    )

    rows = session.execute(statement).all()

    return [
        {
            "stockcode": row.stockcode,
            "description": row.description,
            "total_quantity": float(row.total_quantity or 0.0),
            "total_revenue": float(row.total_revenue or 0.0),
            "transaction_count": row.transaction_count,
        }
        for row in rows
    ]


def get_product_summary(
    session: Session,
    stockcode: str,
    include_cancellations: bool = True,
) -> dict | None:
    """Return transaction and sales summary for one product."""

    if not stockcode or not stockcode.strip():
        raise ValueError("stockcode must not be empty")

    statement = (
        select(
            Transaction.stockcode,
            func.max(Transaction.description).label("description"),
            func.sum(Transaction.quantity).label("total_quantity"),
            func.sum(Transaction.line_amount).label("total_revenue"),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(
            Transaction.stockcode == stockcode.strip(),
            *_product_filters(include_cancellations),
        )
        .group_by(Transaction.stockcode)
    )

    row = session.execute(statement).one_or_none()

    if row is None:
        return None

    return {
        "stockcode": row.stockcode,
        "description": row.description,
        "total_quantity": float(row.total_quantity or 0.0),
        "total_revenue": float(row.total_revenue or 0.0),
        "transaction_count": row.transaction_count,
    }
