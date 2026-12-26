
"""Time-based sales trend analytics."""

from sqlalchemy import case, extract, func, select
from sqlalchemy.orm import Session

from ..database.models import Transaction

NORMAL_SALE = "NORMAL_SALE"
CANCELLATION_CANDIDATE = "CANCELLATION_CANDIDATE"


def get_monthly_sales_trends(session: Session) -> list[dict]:
    """Return monthly transaction and sales summaries.

    Uses invoicedate, the timestamp column, for date grouping.
    Amounts represent stored line_amount values, not profit.
    """

    year_expr = extract("year", Transaction.invoicedate)
    month_expr = extract("month", Transaction.invoicedate)

    total_amount = func.coalesce(
        func.sum(Transaction.line_amount), 0.0
    )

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

    statement = (
        select(
            year_expr.label("year"),
            month_expr.label("month"),
            total_amount.label("total_recorded_amount"),
            normal_sales_amount.label("normal_sales_amount"),
            cancellation_amount.label("cancellation_candidate_amount"),
            func.count(Transaction.id).label("transaction_count"),
        )
        .where(Transaction.invoicedate.is_not(None))
        .group_by(year_expr, month_expr)
        .order_by(year_expr, month_expr)
    )

    rows = session.execute(statement).all()

    return [
        {
            "year": int(row.year),
            "month": int(row.month),
            "period": f"{int(row.year):04d}-{int(row.month):02d}",
            "total_recorded_amount": float(row.total_recorded_amount),
            "normal_sales_amount": float(row.normal_sales_amount),
            "cancellation_candidate_amount": float(
                row.cancellation_candidate_amount
            ),
            "transaction_count": row.transaction_count,
        }
        for row in rows
    ]
