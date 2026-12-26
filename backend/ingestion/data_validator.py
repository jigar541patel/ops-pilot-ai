"""Data validation before database insertion.

Performs a series of checks on the cleaned/classified DataFrame and produces a
validation summary with errors, warnings, and passed checks.

The validator does NOT reject an entire dataset merely because some optional
fields (e.g. Customer ID, Description) are missing. Missing values in
optional fields are reported as warnings, not hard errors.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .constants import (
    CANONICAL_COLUMNS,
    CLASSIFICATION_REASON_COLUMN,
    IS_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    IS_CANCELLATION_CANDIDATE,
    IS_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    LINE_AMOUNT_COLUMN,
    MANDATORY_VALUE_COLUMNS,
    OPTIONAL_VALUE_COLUMNS,
    REQUIRED_COLUMNS,
    SOURCE_ROW_COLUMN,
    SOURCE_SHEET_COLUMN,
    TRANSACTION_TYPE_COLUMN,
)


@dataclass
class ValidationSummary:
    """Result of validating a DataFrame."""

    passed: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: dict[str, str] = field(default_factory=dict)
    row_count: int = 0
    column_count: int = 0

    def add_check(self, name: str, status: str, detail: str = "") -> None:
        self.checks[name] = f"{status}: {detail}".strip()

    def add_error(self, message: str) -> None:
        self.errors.append(message)
        self.passed = False

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)


def validate_dataframe(
    df: pd.DataFrame,
    *,
    expected_row_count: Optional[int] = None,
) -> ValidationSummary:
    """Validate a DataFrame before persistence.

    Parameters
    ----------
    df:
        DataFrame to validate.
    expected_row_count:
        If provided, the row count is compared against this value to detect
        records silently lost between loading and persistence.

    Returns
    -------
    ValidationSummary
        Errors, warnings, passed checks, and an overall passed flag.
    """
    summary = ValidationSummary()
    summary.row_count = int(len(df))
    summary.column_count = int(len(df.columns))

    # --- 1. Required columns exist ---
    missing_required = REQUIRED_COLUMNS - set(df.columns)
    if missing_required:
        summary.add_error(
            f"Missing required columns: {sorted(missing_required)}. "
            f"Present columns: {sorted(df.columns)}."
        )
    else:
        summary.add_check("required_columns", "PASSED", "All required columns present.")

    # --- 2. No unexpected nulls in mandatory fields ---
    mandatory_present = MANDATORY_VALUE_COLUMNS & set(df.columns)
    for col in sorted(mandatory_present):
        null_count = int(df[col].isna().sum())
        if null_count > 0:
            summary.add_error(
                f"Mandatory field '{col}' has {null_count} null value(s)."
            )
        else:
            summary.add_check(f"mandatory_not_null_{col}", "PASSED", "No nulls.")

    # --- 3. Optional fields missing values -> warning only (not a rejection) ---
    for col in sorted(OPTIONAL_VALUE_COLUMNS & set(df.columns)):
        null_count = int(df[col].isna().sum())
        if null_count > 0:
            summary.add_warning(
                f"Optional field '{col}' has {null_count} null value(s). "
                f"This does not invalidate the dataset."
            )
        else:
            summary.add_check(f"optional_{col}", "PASSED", "No nulls.")

    # --- 4. Invoice identifiers are valid strings ---
    if "invoice" in df.columns:
        non_null_invoices = df["invoice"].dropna()
        if len(non_null_invoices) > 0:
            non_string = non_null_invoices.map(lambda x: not isinstance(x, str))
            bad_count = int(non_string.sum())
            if bad_count > 0:
                summary.add_error(
                    f"{bad_count} invoice identifier(s) are not valid strings."
                )
            else:
                summary.add_check("invoice_valid_strings", "PASSED", "All invoices are strings.")
        else:
            summary.add_warning("Invoice column contains only nulls.")

    # --- 5. Dates are parseable ---
    if "invoicedate" in df.columns:
        unparseable = int(df["invoicedate"].isna().sum())
        # Note: NaT may come from genuinely null source dates; count as warning
        # if a large fraction, but not an error for isolated nulls.
        total = len(df)
        if unparseable > 0 and unparseable == total:
            summary.add_error("All InvoiceDate values are unparseable/null.")
        elif unparseable > 0:
            summary.add_warning(
                f"{unparseable} InvoiceDate value(s) are null/unparseable."
            )
        else:
            summary.add_check("dates_parseable", "PASSED", "All dates parseable.")

    # --- 6. Quantity and price are numeric ---
    for col in ("quantity", "price"):
        if col in df.columns:
            non_null = df[col].dropna()
            if len(non_null) > 0:
                numeric = pd.to_numeric(non_null, errors="coerce").notna()
                bad_count = int((~numeric).sum())
                if bad_count > 0:
                    summary.add_error(f"{bad_count} non-numeric value(s) in '{col}'.")
                else:
                    summary.add_check(f"{col}_numeric", "PASSED", "All values numeric.")

    # --- 7. Derived monetary amounts are valid ---
    if LINE_AMOUNT_COLUMN in df.columns:
        bad_amounts = int(df[LINE_AMOUNT_COLUMN].isna().sum())
        if bad_amounts > 0:
            summary.add_warning(
                f"{bad_amounts} line_amount value(s) could not be computed "
                f"(null quantity or price)."
            )
        else:
            summary.add_check("line_amount_valid", "PASSED", "All line amounts computable.")

    # --- 8. Source records are traceable ---
    for col in (SOURCE_SHEET_COLUMN, SOURCE_ROW_COLUMN):
        if col in df.columns:
            null_count = int(df[col].isna().sum())
            if null_count > 0:
                summary.add_warning(
                    f"{null_count} row(s) missing source traceability ({col})."
                )
            else:
                summary.add_check(f"traceable_{col}", "PASSED", "All rows traceable.")

    # --- 9. No records silently lost between stages ---
    if expected_row_count is not None:
        if summary.row_count != expected_row_count:
            summary.add_error(
                f"Row count mismatch: expected {expected_row_count}, "
                f"got {summary.row_count}. Records may have been silently lost."
            )
        else:
            summary.add_check("row_count_preserved", "PASSED", f"{summary.row_count} rows preserved.")

    # --- 10. Classification fields present ---
    for col in (TRANSACTION_TYPE_COLUMN, CLASSIFICATION_REASON_COLUMN):
        if col in df.columns:
            summary.add_check(f"classification_{col}", "PASSED", "Present.")
        else:
            summary.add_warning(f"Classification column '{col}' not present.")

    for col in (IS_CANCELLATION_CANDIDATE, IS_ACCOUNTING_ADJUSTMENT_CANDIDATE, IS_OPERATIONAL_ADJUSTMENT_CANDIDATE):
        if col in df.columns:
            summary.add_check(f"classification_{col}", "PASSED", "Present.")

    return summary
