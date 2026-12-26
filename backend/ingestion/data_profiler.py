"""Data profiling.

Generates a comprehensive data-quality report from the loaded (and optionally
cleaned/classified) DataFrame. The report is produced as JSON
(machine-readable) and as human-readable Markdown/CSV.

No previously observed numbers are hardcoded; every statistic is recalculated
from the source data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from .constants import (
    CANONICAL_COLUMNS,
    CLASSIFICATION_REASON_COLUMN,
    IS_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    IS_CANCELLATION_CANDIDATE,
    IS_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    LINE_AMOUNT_COLUMN,
    SOURCE_SHEET_COLUMN,
    TRANSACTION_TYPE_COLUMN,
)


@dataclass
class ProfileReport:
    """Comprehensive data-profile report."""

    total_rows: int = 0
    total_columns: int = 0
    date_range_min: Optional[str] = None
    date_range_max: Optional[str] = None
    column_types: dict[str, str] = field(default_factory=dict)
    missing_values: dict[str, int] = field(default_factory=dict)
    missing_percentages: dict[str, float] = field(default_factory=dict)
    exact_duplicate_occurrences: int = 0
    unique_invoices: int = 0
    unique_stock_codes: int = 0
    unique_customers: int = 0
    unique_countries: int = 0
    negative_quantities: int = 0
    zero_quantities: int = 0
    positive_quantities: int = 0
    negative_prices: int = 0
    zero_prices: int = 0
    cancellation_invoice_rows: int = 0
    accounting_adjustment_candidates: int = 0
    operational_adjustment_candidates: int = 0
    source_sheets: dict[str, int] = field(default_factory=dict)
    classification_counts: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "total_rows": self.total_rows,
            "total_columns": self.total_columns,
            "date_range": {
                "min": self.date_range_min,
                "max": self.date_range_max,
            },
            "column_data_types": self.column_types,
            "missing_values": self.missing_values,
            "missing_percentages": {
                k: round(v, 4) for k, v in self.missing_percentages.items()
            },
            "exact_duplicate_occurrences": self.exact_duplicate_occurrences,
            "unique_invoices": self.unique_invoices,
            "unique_stock_codes": self.unique_stock_codes,
            "unique_customers": self.unique_customers,
            "unique_countries": self.unique_countries,
            "negative_quantities": self.negative_quantities,
            "zero_quantities": self.zero_quantities,
            "positive_quantities": self.positive_quantities,
            "negative_prices": self.negative_prices,
            "zero_prices": self.zero_prices,
            "cancellation_invoice_rows": self.cancellation_invoice_rows,
            "accounting_adjustment_candidates": self.accounting_adjustment_candidates,
            "operational_adjustment_candidates": self.operational_adjustment_candidates,
            "source_sheets": self.source_sheets,
            "classification_counts": self.classification_counts,
        }


def profile_dataframe(
    df: pd.DataFrame,
    *,
    include_classification: bool = True,
) -> ProfileReport:
    """Build a comprehensive profile of the DataFrame.

    Parameters
    ----------
    df:
        DataFrame to profile.
    include_classification:
        Whether to include classification statistics (requires classifier
        output columns to be present).

    Returns
    -------
    ProfileReport
        The populated report.
    """
    report = ProfileReport()
    report.total_rows = int(len(df))
    report.total_columns = int(len(df.columns))

    # Column data types (as strings for JSON serialization).
    report.column_types = {c: str(df[c].dtype) for c in df.columns}

    # Missing values and percentages.
    if report.total_rows > 0:
        missing = df.isna().sum()
        report.missing_values = {c: int(v) for c, v in missing.items()}
        report.missing_percentages = {
            c: round(float(v) / report.total_rows * 100, 4)
            for c, v in missing.items()
        }

    # Date range.
    if "invoicedate" in df.columns:
        dates = pd.to_datetime(df["invoicedate"], errors="coerce")
        valid_dates = dates.dropna()
        if len(valid_dates) > 0:
            report.date_range_min = str(valid_dates.min())
            report.date_range_max = str(valid_dates.max())

    # Exact duplicates (all columns).
    report.exact_duplicate_occurrences = int(df.duplicated().sum())

    # Unique counts.
    if "invoice" in df.columns:
        report.unique_invoices = int(df["invoice"].nunique(dropna=True))
    if "stockcode" in df.columns:
        report.unique_stock_codes = int(df["stockcode"].nunique(dropna=True))
    if "customer_id" in df.columns:
        report.unique_customers = int(df["customer_id"].nunique(dropna=True))
    if "country" in df.columns:
        report.unique_countries = int(df["country"].nunique(dropna=True))

    # Quantity buckets.
    if "quantity" in df.columns:
        qty = pd.to_numeric(df["quantity"], errors="coerce")
        report.negative_quantities = int((qty < 0).sum())
        report.zero_quantities = int((qty == 0).sum())
        report.positive_quantities = int((qty > 0).sum())

    # Price buckets.
    if "price" in df.columns:
        price = pd.to_numeric(df["price"], errors="coerce")
        report.negative_prices = int((price < 0).sum())
        report.zero_prices = int((price == 0).sum())

    # Cancellation invoice rows (invoice starts with 'C').
    if "invoice" in df.columns:
        inv = df["invoice"].astype(str)
        report.cancellation_invoice_rows = int(
            inv.str.startswith("C", na=False).sum()
        )

    # Source sheet distribution.
    if SOURCE_SHEET_COLUMN in df.columns:
        report.source_sheets = {
            str(k): int(v) for k, v in df[SOURCE_SHEET_COLUMN].value_counts(dropna=False).items()
        }

    # Classification statistics (candidates, not ground truth).
    if include_classification:
        if TRANSACTION_TYPE_COLUMN in df.columns:
            vc = df[TRANSACTION_TYPE_COLUMN].value_counts(dropna=False)
            report.classification_counts = {str(k): int(v) for k, v in vc.items()}
        for col, key in (
            (IS_CANCELLATION_CANDIDATE, "cancellation_candidate_rows"),
            (IS_ACCOUNTING_ADJUSTMENT_CANDIDATE, "accounting_adjustment_candidate_rows"),
            (IS_OPERATIONAL_ADJUSTMENT_CANDIDATE, "operational_adjustment_candidate_rows"),
        ):
            if col in df.columns:
                report.classification_counts[key] = int(df[col].sum())

    return report


def report_to_markdown(report: ProfileReport) -> str:
    """Render the profile report as human-readable Markdown."""
    lines = []
    lines.append("# Data Profile Report")
    lines.append("")
    lines.append("## Overview")
    lines.append(f"- Total rows: {report.total_rows:,}")
    lines.append(f"- Total columns: {report.total_columns}")
    lines.append(f"- Date range: {report.date_range_min} to {report.date_range_max}")
    lines.append("")

    lines.append("## Column Data Types")
    for col, dtype in report.column_types.items():
        lines.append(f"- {col}: {dtype}")
    lines.append("")

    lines.append("## Missing Values")
    for col in report.missing_values:
        n = report.missing_values[col]
        pct = report.missing_percentages.get(col, 0.0)
        lines.append(f"- {col}: {n:,} ({pct:.2f}%)")
    lines.append("")

    lines.append("## Duplicates")
    lines.append(f"- Exact duplicate occurrences: {report.exact_duplicate_occurrences:,}")
    lines.append("")

    lines.append("## Cardinality")
    lines.append(f"- Unique invoices: {report.unique_invoices:,}")
    lines.append(f"- Unique stock codes: {report.unique_stock_codes:,}")
    lines.append(f"- Unique customers: {report.unique_customers:,}")
    lines.append(f"- Unique countries: {report.unique_countries:,}")
    lines.append("")

    lines.append("## Quantity & Price")
    lines.append(f"- Negative quantities: {report.negative_quantities:,}")
    lines.append(f"- Zero quantities: {report.zero_quantities:,}")
    lines.append(f"- Positive quantities: {report.positive_quantities:,}")
    lines.append(f"- Negative prices: {report.negative_prices:,}")
    lines.append(f"- Zero prices: {report.zero_prices:,}")
    lines.append("")

    lines.append("## Transaction Classification (candidates, not ground truth)")
    lines.append(f"- Cancellation invoice rows: {report.cancellation_invoice_rows:,}")
    lines.append(f"- Accounting adjustment candidates: {report.accounting_adjustment_candidates:,}")
    lines.append(f"- Operational adjustment candidates: {report.operational_adjustment_candidates:,}")
    if report.classification_counts:
        lines.append("- By type:")
        for label, count in report.classification_counts.items():
            lines.append(f"  - {label}: {count:,}")
    lines.append("")

    lines.append("## Source Sheets")
    for sheet, count in report.source_sheets.items():
        lines.append(f"- {sheet}: {count:,} rows")
    lines.append("")

    return "\n".join(lines)


def report_to_csv_rows(report: ProfileReport) -> list[list[str]]:
    """Render the profile report as CSV rows (header + data)."""
    rows = [["metric", "value"]]
    d = report.to_dict()
    _flatten(d, rows)
    return rows


def _flatten(obj, rows, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            _flatten(v, rows, f"{prefix}{k}.")
    elif isinstance(obj, list):
        rows.append([prefix.rstrip("."), ", ".join(str(x) for x in obj)])
    else:
        rows.append([prefix.rstrip("."), str(obj)])
