
"""Revenue analytics using the persisted transaction records."""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..database.models import Transaction


NORMAL_SALE = "NORMAL_SALE"
CANCELLATION_CANDIDATE = "CANCELLATION_CANDIDATE"


def get_revenue_summary(session: Session) -> dict:
    """Return revenue totals and transaction counts.

    These figures represent recorded line amounts, not net profit.
    """

    normal_sales_amount = func.coalesce(
        func.sum(
            case(
                (
                    Transaction.transaction_type == NORMAL_SALE,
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
                    Transaction.transaction_type == CANCELLATION_CANDIDATE,
                    Transaction.line_amount,
                ),
                else_=0.0,
            )
        ),
        0.0,
    )

    total_recorded_amount = func.coalesce(
        func.sum(Transaction.line_amount),
        0.0,
    )

    statement = select(
        total_recorded_amount.label("total_recorded_amount"),
        normal_sales_amount.label("normal_sales_amount"),
        cancellation_amount.label("cancellation_candidate_amount"),
        func.count(Transaction.id).label("total_transaction_lines"),
    )

    result = session.execute(statement).one()

    return {
        "total_recorded_amount": float(result.total_recorded_amount),
        "normal_sales_amount": float(result.normal_sales_amount),
        "cancellation_candidate_amount": float(
            result.cancellation_candidate_amount
        ),
        "total_transaction_lines": result.total_transaction_lines,
        "currency": "GBP",
        "note": (
            "Amounts are calculated from stored line_amount values. "
            "They are not profit or margin figures."
        ),
    }


def get_sales_by_transaction_type(session: Session) -> list[dict]:
    """Return transaction counts and recorded amounts by transaction type."""

    statement = (
        select(
            Transaction.transaction_type,
            func.count(Transaction.id).label("transaction_count"),
            func.coalesce(
                func.sum(Transaction.line_amount),
                0.0,
            ).label("total_amount"),
        )
        .group_by(Transaction.transaction_type)
        .order_by(Transaction.transaction_type)
    )

    results = session.execute(statement).all()

    return [
        {
            "transaction_type": row.transaction_type or "UNCLASSIFIED",
            "transaction_count": row.transaction_count,
            "total_amount": float(row.total_amount),
        }
        for row in results
    ]
