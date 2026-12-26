"""Conservative, configurable data cleaning.

Cleans and standardizes the loaded DataFrame without destroying information:

* The original raw dataset is preserved (a copy is returned).
* Missing Customer IDs and missing descriptions are NOT removed.
* Negative quantities and negative prices are NOT removed.
* Missing Customer IDs are NOT replaced with fake identifiers.
* Invoice and stock codes are preserved as strings (never cast to float).
* Transaction date and monetary precision are preserved.

Derived fields are added:
    line_amount        = Quantity x Price
    invoice_date       = parsed InvoiceDate (date only)
    invoice_year       = year component
    invoice_month      = month component

Every transformation is documented in the returned ``CleaningReport``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from .constants import (
    CANONICAL_COLUMNS,
    CLASSIFICATION_REASON_COLUMN,
    INVOICE_DATE_COLUMN,
    INVOICE_MONTH_COLUMN,
    INVOICE_YEAR_COLUMN,
    IS_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    IS_CANCELLATION_CANDIDATE,
    IS_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    LINE_AMOUNT_COLUMN,
    SOURCE_ROW_COLUMN,
    SOURCE_SHEET_COLUMN,
    TRANSACTION_TYPE_COLUMN,
)


@dataclass
class CleaningReport:
    """Documentation of every cleaning transformation applied."""

    input_row_count: int = 0
    output_row_count: int = 0
    rows_dropped: int = 0
    transformations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add(self, message: str) -> None:
        self.transformations.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def _strip_string_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Strip leading/trailing whitespace from string columns (null-safe)."""
    for col in columns:
        if col in df.columns:
            df[col] = df[col].map(lambda x: x.strip() if isinstance(x, str) else x)
    return df


def clean_data(
    df: pd.DataFrame,
    *,
    remove_fully_blank_rows: bool = True,
    standardize_types: bool = True,
    add_derived_fields: bool = True,
) -> tuple[pd.DataFrame, CleaningReport]:
    """Clean and standardize the DataFrame conservatively.

    Parameters
    ----------
    df:
        Input DataFrame (typically classifier output).
    remove_fully_blank_rows:
        If True, drop rows where every value is NaN. These carry no
        information and can interfere with downstream indexing.
    standardize_types:
        If True, standardize column dtypes (strings for codes, numerics for
        quantity/price, datetime for dates).
    add_derived_fields:
        If True, add ``line_amount``, ``invoice_date``, ``invoice_year``,
        and ``invoice_month``.

    Returns
    -------
    (cleaned_df, report)
        The cleaned DataFrame and a CleaningReport documenting all changes.
    """
    report = CleaningReport()
    report.input_row_count = len(df)
    result = df.copy()

    report.add("Loaded raw dataset preserved; cleaning operates on a copy.")

    # 1. Remove fully blank rows (no information content).
    if remove_fully_blank_rows:
        before = len(result)
        result = result.dropna(how="all").reset_index(drop=True)
        dropped = before - len(result)
        report.rows_dropped = dropped
        report.add(
            f"Removed {dropped} fully blank row(s) (all values NaN). "
            f"No partial-row removal was performed."
        )

    # 2. Standardize string columns (whitespace handling, null-safe).
    string_columns = ["invoice", "stockcode", "country", "description"]
    before_nulls = {c: int(result[c].isna().sum()) for c in string_columns if c in result.columns}
    _strip_string_columns(result, string_columns)
    report.add(
        "Stripped leading/trailing whitespace from string columns "
        f"({string_columns}); nulls left unchanged."
    )

    # 3. Standardize data types.
    if standardize_types:
        # Preserve invoice and stock codes as strings explicitly (never float).
        for col in ["invoice", "stockcode"]:
            if col in result.columns:
                result[col] = result[col].astype("string")
        # Country as string.
        if "country" in result.columns:
            result["country"] = result["country"].astype("string")
        # Description as string (nulls preserved via pandas 'string' dtype).
        if "description" in result.columns:
            result["description"] = result["description"].astype("string")
        # Quantity and price as numeric (nullable), nulls preserved.
        if "quantity" in result.columns:
            result["quantity"] = pd.to_numeric(result["quantity"], errors="coerce")
        if "price" in result.columns:
            result["price"] = pd.to_numeric(result["price"], errors="coerce")
        # InvoiceDate -> datetime (nulls -> NaT).
        if "invoicedate" in result.columns:
            result["invoicedate"] = pd.to_datetime(
                result["invoicedate"], errors="coerce"
            )
        report.add(
            "Standardized dtypes: invoice/stockcode/country/description as "
            "string; quantity/price as numeric; invoicedate as datetime. "
            "Nulls preserved; no imputation."
        )

    # 4. Handle null values carefully (document only; no automatic removal).
    for col in ["customer_id", "description"]:
        if col in result.columns:
            null_count = int(result[col].isna().sum())
            if null_count:
                report.warn(
                    f"{null_count} null value(s) in '{col}' preserved; "
                    f"not removed or imputed."
                )

    # 5. Derived fields.
    if add_derived_fields:
        quantity = pd.to_numeric(result.get("quantity"), errors="coerce")
        price = pd.to_numeric(result.get("price"), errors="coerce")
        result[LINE_AMOUNT_COLUMN] = quantity * price
        report.add(
            f"Added '{LINE_AMOUNT_COLUMN}' = Quantity x Price. Note: "
            f"negative quantity x zero price remains zero monetary impact "
            f"(not treated as a financial loss)."
        )

        if "invoicedate" in result.columns:
            result[INVOICE_DATE_COLUMN] = result["invoicedate"].dt.date
            result[INVOICE_YEAR_COLUMN] = result["invoicedate"].dt.year
            result[INVOICE_MONTH_COLUMN] = result["invoicedate"].dt.month
            report.add(
                f"Added '{INVOICE_DATE_COLUMN}', '{INVOICE_YEAR_COLUMN}', "
                f"and '{INVOICE_MONTH_COLUMN}' derived from InvoiceDate."
            )

    # Ensure source traceability columns exist.
    for col in [SOURCE_SHEET_COLUMN, SOURCE_ROW_COLUMN]:
        if col not in result.columns:
            result[col] = pd.NA
            report.warn(f"Source traceability column '{col}' was missing; added as NA.")

    # Ensure classification columns exist (may be added later by classifier).
    for col in [
        TRANSACTION_TYPE_COLUMN,
        CLASSIFICATION_REASON_COLUMN,
        IS_CANCELLATION_CANDIDATE,
        IS_ACCOUNTING_ADJUSTMENT_CANDIDATE,
        IS_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    ]:
        if col not in result.columns:
            result[col] = pd.NA

    report.output_row_count = len(result)
    return result, report
