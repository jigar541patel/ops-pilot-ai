"""Rule-based transaction classification.

Classifies each transaction into one of several candidate categories using
explicit, explainable rules. Categories are treated as *candidates*, not
guaranteed ground truth, and overlapping indicators are recorded separately
so that ambiguous records are never silently confirmed as sales or refunds.

Rules
-----
1. CANCELLATION_CANDIDATE : invoice number starts with ``C``.
2. ACCOUNTING_ADJUSTMENT_CANDIDATE : price < 0, OR description contains
   ``bad debt`` (case-insensitive).
3. OPERATIONAL_ADJUSTMENT_CANDIDATE : quantity < 0 AND price == 0 AND the
   invoice is NOT a cancellation candidate.
4. ZERO_PRICE_TRANSACTION : price == 0 (and not already captured above).
5. NORMAL_SALE : none of the above indicators apply.
6. UNCLASSIFIED : fallback when no rule matches.

Classification precedence for the single ``transaction_type`` label is:
ACCOUNTING_ADJUSTMENT_CANDIDATE > OPERATIONAL_ADJUSTMENT_CANDIDATE >
CANCELLATION_CANDIDATE > ZERO_PRICE_TRANSACTION > NORMAL_SALE > UNCLASSIFIED.

All boolean indicator columns are always populated independently of the
chosen ``transaction_type`` so that no signal is lost.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from .constants import (
    ACCOUNTING_ADJUSTMENT_KEYWORD,
    CANCELLATION_PREFIX,
    CLASSIFICATION_REASON_COLUMN,
    IS_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    IS_CANCELLATION_CANDIDATE,
    IS_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    TRANSACTION_TYPE_COLUMN,
    TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_NORMAL_SALE,
    TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    TYPE_UNCLASSIFIED,
    TYPE_ZERO_PRICE_TRANSACTION,
)

# Precedence order for choosing a single transaction_type label.
_TYPE_PRECEDENCE: list[str] = [
    TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_ZERO_PRICE_TRANSACTION,
    TYPE_NORMAL_SALE,
    TYPE_UNCLASSIFIED,
]


def _describe_reason(
    row: pd.Series,
    is_cancellation: bool,
    is_accounting: bool,
    is_operational: bool,
    is_zero_price: bool,
) -> str:
    """Build a human-readable explanation for a row's classification."""
    indicators: list[str] = []
    if is_accounting:
        indicators.append("accounting adjustment (negative price or 'bad debt')")
    if is_operational:
        indicators.append(
            "operational adjustment (negative quantity, zero price, non-cancellation)"
        )
    if is_cancellation:
        indicators.append("candidate cancellation (invoice starts with 'C')")
    if is_zero_price and not is_accounting and not is_operational:
        indicators.append("zero price")
    if not indicators:
        indicators.append("no adjustment/cancellation indicator")
    return "; ".join(indicators)


def classify_transactions(
    df: pd.DataFrame,
    *,
    invoice_column: str = "invoice",
    quantity_column: str = "quantity",
    price_column: str = "price",
    description_column: str = "description",
    classification_reason_column: str = CLASSIFICATION_REASON_COLUMN,
    transaction_type_column: str = TRANSACTION_TYPE_COLUMN,
    is_cancellation_column: str = IS_CANCELLATION_CANDIDATE,
    is_accounting_column: str = IS_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    is_operational_column: str = IS_OPERATIONAL_ADJUSTMENT_CANDIDATE,
) -> pd.DataFrame:
    """Classify transactions using explicit, explainable rules.

    Parameters
    ----------
    df:
        Input DataFrame. Must contain invoice, quantity, price, and
        description columns. Original fields are preserved.
    invoice_column, quantity_column, price_column, description_column:
        Names of the source columns.
    classification_reason_column, transaction_type_column,
    is_cancellation_column, is_accounting_column, is_operational_column:
        Names for the generated output columns.

    Returns
    -------
    pd.DataFrame
        A copy of ``df`` with classification columns added. The input is not
        modified.
    """
    result = df.copy()

    # Ensure string-typed invoice for prefix checks (do not mutate in place
    # beyond adding columns).
    invoice = result[invoice_column].astype(str)

    is_cancellation = invoice.str.startswith(CANCELLATION_PREFIX, na=False)

    # Accounting adjustment: negative price OR description contains 'bad debt'.
    price = pd.to_numeric(result[price_column], errors="coerce")
    description = result[description_column].astype(str)
    is_negative_price = price < 0
    is_bad_debt = description.str.contains(
        ACCOUNTING_ADJUSTMENT_KEYWORD, case=False, na=False, regex=False
    )
    is_accounting = is_negative_price | is_bad_debt

    # Operational adjustment: negative quantity AND zero price AND not a
    # cancellation candidate.
    quantity = pd.to_numeric(result[quantity_column], errors="coerce")
    is_negative_quantity = quantity < 0
    is_zero_price = price == 0
    is_operational = (
        is_negative_quantity & is_zero_price & (~is_cancellation)
    )

    # Zero-price transaction (price == 0, not already an adjustment).
    is_zero_price_transaction = is_zero_price & (~is_accounting) & (~is_operational)

    # Write boolean indicator columns.
    result[is_cancellation_column] = is_cancellation
    result[is_accounting_column] = is_accounting
    result[is_operational_column] = is_operational

    # Choose a single transaction_type label by precedence.
    transaction_type = pd.Series(TYPE_UNCLASSIFIED, index=result.index, dtype=object)
    for type_label in _TYPE_PRECEDENCE:
        if type_label == TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE:
            mask = is_accounting
        elif type_label == TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE:
            mask = is_operational
        elif type_label == TYPE_CANCELLATION_CANDIDATE:
            mask = is_cancellation
        elif type_label == TYPE_ZERO_PRICE_TRANSACTION:
            mask = is_zero_price_transaction
        elif type_label == TYPE_NORMAL_SALE:
            mask = (
                (~is_accounting)
                & (~is_operational)
                & (~is_cancellation)
                & (~is_zero_price_transaction)
            )
        else:
            mask = pd.Series(False, index=result.index)
        # Only assign where not already assigned (precedence order preserved).
        unassigned = transaction_type == TYPE_UNCLASSIFIED
        transaction_type = transaction_type.mask(unassigned & mask, type_label)

    result[transaction_type_column] = transaction_type

    # Build classification reasons.
    reasons = []
    for _, row in result.iterrows():  # noqa: PLC0415 - clarity over micro-opt here
        reasons.append(
            _describe_reason(
                row,
                bool(row[is_cancellation_column]),
                bool(row[is_accounting_column]),
                bool(row[is_operational_column]),
                bool(is_zero_price_transaction.loc[row.name]),
            )
        )
    result[classification_reason_column] = reasons

    return result


def classification_summary(df: pd.DataFrame) -> dict:
    """Return a summary dictionary of classification counts."""
    type_col = TRANSACTION_TYPE_COLUMN
    return {
        "total_rows": int(len(df)),
        "by_type": {
            label: int((df[type_col] == label).sum())
            for label in [
                TYPE_NORMAL_SALE,
                TYPE_CANCELLATION_CANDIDATE,
                TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE,
                TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE,
                TYPE_ZERO_PRICE_TRANSACTION,
                TYPE_UNCLASSIFIED,
            ]
        },
        "cancellation_candidate_rows": int(df[IS_CANCELLATION_CANDIDATE].sum()),
        "accounting_adjustment_candidate_rows": int(
            df[IS_ACCOUNTING_ADJUSTMENT_CANDIDATE].sum()
        ),
        "operational_adjustment_candidate_rows": int(
            df[IS_OPERATIONAL_ADJUSTMENT_CANDIDATE].sum()
        ),
    }
