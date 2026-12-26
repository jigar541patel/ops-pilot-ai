"""Multi-level duplicate analysis.

Implements duplicate detection at four levels:

A. Exact row duplicates          - all original transaction fields identical
B. Duplicate invoice lines       - repeated line combinations within an invoice
C. Cross-worksheet duplicates    - records present in both worksheets
D. Full invoice comparison       - complete line-item equality for invoices
                                  appearing in both worksheets

CRITICAL DUPLICATE POLICY:
    Identical-looking transaction lines might represent legitimate purchases.
    There is no unique transaction-line identifier to prove every duplicate is
    erroneous. Duplicates are therefore NOT automatically deleted.

    Configurable handling policies:
    - KEEP_ALL (default): preserve every row.
    - REMOVE_CONFIRMED_CROSS_SHEET_DUPLICATES: remove records only when the
      complete invoice comparison establishes the same invoice is repeated
      across sheets AND the removal decision is explicitly documented.
    - CUSTOM: placeholder for a future configurable rule.

    Every removal is recorded in an audit trail with its reason and original
    source information. ``drop_duplicates()`` is never used as an unexplained
    cleaning operation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from .constants import (
    CANONICAL_COLUMNS,
    DEFAULT_DUPLICATE_POLICY,
    POLICY_KEEP_ALL,
    POLICY_REMOVE_CONFIRMED_CROSS_SHEET,
    SOURCE_ROW_COLUMN,
    SOURCE_SHEET_COLUMN,
    VALID_DUPLICATE_POLICIES,
)

# The "original transaction fields" used for exact-row duplicate comparison.
ORIGINAL_TRANSACTION_FIELDS = [
    "invoice",
    "stockcode",
    "description",
    "quantity",
    "invoicedate",
    "price",
    "customer_id",
    "country",
]


def _normalize_value(v):
    """Normalize a cell value so that NaN/NaT compares equal to NaN/NaT.

    Plain ``NaN == NaN`` is ``False``, which would make two otherwise
    identical lines (e.g. both with a missing Customer ID) compare as
    different. Missing values are normalized to ``None`` so they compare
    equal to each other while remaining distinct from real values.
    """
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def _line_tuples(subset: pd.DataFrame, fields: list[str]) -> tuple:
    """Return a canonical, NaN-safe tuple of sorted line-item tuples."""
    rows = subset[fields].sort_values(list(fields))
    return tuple(
        tuple(_normalize_value(v) for v in row)
        for row in rows.itertuples(index=False, name=None)
    )

# Columns used for duplicate invoice line analysis (within a single invoice).
INVOICE_LINE_FIELDS = [
    "stockcode",
    "description",
    "quantity",
    "invoicedate",
    "price",
    "customer_id",
    "country",
]


@dataclass
class DuplicateRemovalRecord:
    """A single record removed (or slated for removal) during dedup."""

    source_sheet: str
    source_row: int
    invoice: str
    reason: str
    duplicate_level: str


@dataclass
class DuplicateAnalysisResult:
    """Full results of multi-level duplicate analysis."""

    policy: str = DEFAULT_DUPLICATE_POLICY

    # Level A: exact row duplicates
    exact_duplicate_occurrences: int = 0
    rows_in_exact_duplicate_groups: int = 0
    exact_duplicate_groups: int = 0
    exact_duplicate_group_sizes: list[int] = field(default_factory=list)

    # Level B: duplicate invoice lines
    invoices_with_repeated_lines: int = 0
    repeated_line_groups: int = 0

    # Level C: cross-worksheet duplicates
    cross_worksheet_exact_matches: int = 0
    common_invoices: int = 0

    # Level D: full invoice comparison
    fully_identical_invoices: int = 0
    invoices_with_differences: int = 0
    differing_invoice_ids: list[str] = field(default_factory=list)

    # Removal audit
    removed_records: list[DuplicateRemovalRecord] = field(default_factory=list)
    total_removed: int = 0

    # Per-level detail (DataFrames, may be large; optional to include)
    exact_duplicate_detail: Optional[pd.DataFrame] = None
    cross_worksheet_detail: Optional[pd.DataFrame] = None

    def to_summary_dict(self) -> dict:
        """Return a JSON-serializable summary dictionary."""
        return {
            "policy": self.policy,
            "exact_row_duplicates": {
                "duplicate_occurrences": self.exact_duplicate_occurrences,
                "rows_in_duplicate_groups": self.rows_in_exact_duplicate_groups,
                "duplicate_groups": self.exact_duplicate_groups,
                "top_group_sizes": self.exact_duplicate_group_sizes[:10],
            },
            "duplicate_invoice_lines": {
                "invoices_with_repeated_lines": self.invoices_with_repeated_lines,
                "repeated_line_groups": self.repeated_line_groups,
            },
            "cross_worksheet_duplicates": {
                "exact_matching_records": self.cross_worksheet_exact_matches,
                "common_invoices": self.common_invoices,
            },
            "full_invoice_comparison": {
                "fully_identical_invoices": self.fully_identical_invoices,
                "invoices_with_differences": self.invoices_with_differences,
                "differing_invoice_ids": self.differing_invoice_ids[:20],
            },
            "removal_audit": {
                "total_removed": self.total_removed,
                "removed_records": [
                    {
                        "source_sheet": r.source_sheet,
                        "source_row": r.source_row,
                        "invoice": r.invoice,
                        "reason": r.reason,
                        "duplicate_level": r.duplicate_level,
                    }
                    for r in self.removed_records
                ],
            },
        }


def analyze_exact_row_duplicates(
    df: pd.DataFrame,
) -> tuple[dict, Optional[pd.DataFrame]]:
    """Level A: exact row duplicates across all original transaction fields.

    Returns a stats dict and an optional detail DataFrame of all rows that
    belong to duplicate groups.
    """
    fields = [c for c in ORIGINAL_TRANSACTION_FIELDS if c in df.columns]
    if not fields:
        return {
            "duplicate_occurrences": 0,
            "rows_in_duplicate_groups": 0,
            "duplicate_groups": 0,
            "top_group_sizes": [],
        }, None

    # Count occurrences per group (dropna=False so NaN values group together).
    group_sizes = df.groupby(fields, dropna=False).size()
    duplicate_groups = group_sizes[group_sizes > 1]
    duplicate_occurrences = int((group_sizes - 1).sum())  # extra copies beyond first
    rows_in_groups = int(duplicate_groups.sum())
    num_groups = int(len(duplicate_groups))
    top_sizes = [int(v) for v in duplicate_groups.sort_values(ascending=False).head(10)]

    detail: Optional[pd.DataFrame] = None
    if num_groups > 0:
        # Flag every row that belongs to a duplicate group.
        is_dup = df.duplicated(subset=fields, keep=False)
        detail = df[is_dup].copy().sort_values(fields)

    return {
        "duplicate_occurrences": duplicate_occurrences,
        "rows_in_duplicate_groups": rows_in_groups,
        "duplicate_groups": num_groups,
        "top_group_sizes": top_sizes,
    }, detail


def analyze_duplicate_invoice_lines(df: pd.DataFrame) -> dict:
    """Level B: repeated line combinations within the same invoice.

    Groups by (invoice, stockcode, description, quantity, invoicedate, price,
    customer_id, country) and reports invoices containing repeated lines.
    """
    fields = ["invoice"] + [c for c in INVOICE_LINE_FIELDS if c in df.columns]
    if "invoice" not in df.columns:
        return {
            "invoices_with_repeated_lines": 0,
            "repeated_line_groups": 0,
        }

    group_sizes = df.groupby(fields, dropna=False).size()
    repeated = group_sizes[group_sizes > 1]
    invoices_with_repeated = int(repeated.index.get_level_values("invoice").nunique())
    num_groups = int(len(repeated))

    return {
        "invoices_with_repeated_lines": invoices_with_repeated,
        "repeated_line_groups": num_groups,
    }


def analyze_cross_worksheet_duplicates(df: pd.DataFrame) -> tuple[dict, Optional[pd.DataFrame]]:
    """Level C: exact records present in both worksheets.

    Requires ``source_sheet`` column. Merges deduplicated records from each
    sheet on all original transaction fields.
    """
    if SOURCE_SHEET_COLUMN not in df.columns:
        return {
            "exact_matching_records": 0,
            "common_invoices": 0,
        }, None

    sheets = df[SOURCE_SHEET_COLUMN].dropna().unique()
    if len(sheets) < 2:
        return {
            "exact_matching_records": 0,
            "common_invoices": 0,
        }, None

    fields = [c for c in ORIGINAL_TRANSACTION_FIELDS if c in df.columns]

    sheet_dfs = {}
    for sheet in sheets:
        sheet_df = df[df[SOURCE_SHEET_COLUMN] == sheet]
        # Deduplicate within the sheet first (per the cross-worksheet method).
        sheet_dfs[sheet] = sheet_df.drop_duplicates(subset=fields).copy()

    # Pairwise merge across all sheets to find records common to >= 2 sheets.
    sheet_list = sorted(sheet_dfs.keys())
    common = sheet_dfs[sheet_list[0]][fields].copy()
    for sheet in sheet_list[1:]:
        common = pd.merge(
            common,
            sheet_dfs[sheet][fields],
            on=fields,
            how="inner",
        )

    exact_matches = int(len(common))
    common_invoices = int(common["invoice"].nunique()) if "invoice" in common.columns else 0

    detail = common.copy() if exact_matches > 0 else None
    return {
        "exact_matching_records": exact_matches,
        "common_invoices": common_invoices,
    }, detail


def compare_full_invoices(df: pd.DataFrame) -> dict:
    """Level D: full invoice comparison for invoices appearing in both worksheets.

    For each invoice present in more than one worksheet, compares the complete
    sorted set of line-item records (all original fields). Reports how many
    invoices are fully identical versus having differences.
    """
    if SOURCE_SHEET_COLUMN not in df.columns or "invoice" not in df.columns:
        return {
            "fully_identical_invoices": 0,
            "invoices_with_differences": 0,
            "common_invoices": 0,
            "differing_invoice_ids": [],
        }

    fields = [c for c in ORIGINAL_TRANSACTION_FIELDS if c in df.columns]
    sheets = df[SOURCE_SHEET_COLUMN].dropna().unique()

    # Invoices present in each sheet.
    invoice_sheets: dict[str, set] = {}
    for sheet in sheets:
        invoice_sheets[sheet] = set(
            df[df[SOURCE_SHEET_COLUMN] == sheet]["invoice"].astype(str).unique()
        )

    all_invoices = set().union(*invoice_sheets.values()) if invoice_sheets else set()
    common_invoices = {
        inv for inv in all_invoices
        if sum(inv in s for s in invoice_sheets.values()) > 1
    }

    fully_identical = 0
    differing = 0
    differing_ids: list[str] = []

    for invoice in sorted(common_invoices):
        # Build a canonical signature per sheet: sorted lines as tuple of tuples.
        signatures = {}
        for sheet in sheets:
            subset = df[
                (df[SOURCE_SHEET_COLUMN] == sheet)
                & (df["invoice"].astype(str) == invoice)
            ]
            signatures[sheet] = _line_tuples(subset, fields)

        sig_list = list(signatures.values())
        if all(s == sig_list[0] for s in sig_list):
            fully_identical += 1
        else:
            differing += 1
            differing_ids.append(str(invoice))

    return {
        "fully_identical_invoices": fully_identical,
        "invoices_with_differences": differing,
        "common_invoices": len(common_invoices),
        "differing_invoice_ids": differing_ids,
    }


def apply_removal_policy(
    df: pd.DataFrame,
    result: DuplicateAnalysisResult,
    cross_sheet_confirmed_invoices: Optional[set] = None,
) -> tuple[pd.DataFrame, DuplicateAnalysisResult]:
    """Apply the configured duplicate removal policy.

    By default (KEEP_ALL) nothing is removed. Under
    REMOVE_CONFIRMED_CROSS_SHEET_DUPLICATES, only records belonging to fully
    identical cross-sheet invoices are removed (keeping one copy per invoice
    per sheet), and every removal is audited.

    Returns the (possibly filtered) DataFrame and an updated result object.
    """
    policy = result.policy
    if policy not in VALID_DUPLICATE_POLICIES:
        raise ValueError(f"Invalid duplicate policy: {policy}")

    if policy == POLICY_KEEP_ALL:
        return df, result

    removed: list[DuplicateRemovalRecord] = []
    filtered = df.copy()

    if policy == POLICY_REMOVE_CONFIRMED_CROSS_SHEET:
        confirmed = cross_sheet_confirmed_invoices or set()
        if not confirmed:
            # No cross-sheet confirmation supplied; nothing to remove.
            return df, result

        fields = [c for c in ORIGINAL_TRANSACTION_FIELDS if c in df.columns]
        # For each confirmed invoice, keep one canonical copy per sheet and
        # remove the rest. Every removal is audited.
        keep_mask = pd.Series(True, index=filtered.index)
        for invoice in sorted(confirmed):
            for sheet in filtered[SOURCE_SHEET_COLUMN].dropna().unique():
                subset = filtered[
                    (filtered["invoice"].astype(str) == str(invoice))
                    & (filtered[SOURCE_SHEET_COLUMN] == sheet)
                ]
                if len(subset) <= 1:
                    continue
                # Keep the first occurrence (lowest source row), drop the rest.
                indices_to_drop = subset.index[1:]
                keep_mask.loc[indices_to_drop] = False
                for idx in indices_to_drop:
                    row = filtered.loc[idx]
                    removed.append(
                        DuplicateRemovalRecord(
                            source_sheet=str(row[SOURCE_SHEET_COLUMN]),
                            source_row=int(row[SOURCE_ROW_COLUMN])
                            if pd.notna(row[SOURCE_ROW_COLUMN])
                            else -1,
                            invoice=str(row["invoice"]),
                            reason=(
                                "Confirmed cross-sheet duplicate invoice: "
                                f"{invoice}; identical across worksheets; "
                                "removal explicitly documented under policy "
                                f"{POLICY_REMOVE_CONFIRMED_CROSS_SHEET}."
                            ),
                            duplicate_level="cross_sheet_invoice",
                        )
                    )

        filtered = filtered[keep_mask].reset_index(drop=True)

    result.removed_records = removed
    result.total_removed = len(removed)
    return filtered, result


def run_duplicate_analysis(
    df: pd.DataFrame,
    *,
    policy: str = DEFAULT_DUPLICATE_POLICY,
    apply_removal: bool = False,
) -> tuple[pd.DataFrame, DuplicateAnalysisResult]:
    """Run the complete multi-level duplicate analysis.

    Parameters
    ----------
    df:
        Input DataFrame (must include ``source_sheet`` for levels C and D).
    policy:
        Duplicate handling policy (default KEEP_ALL).
    apply_removal:
        If True and policy permits, apply the removal policy and return the
        filtered DataFrame. Removals are audited in the result.

    Returns
    -------
    (df, result)
        The DataFrame (filtered if apply_removal=True) and the analysis result.
    """
    if policy not in VALID_DUPLICATE_POLICIES:
        raise ValueError(f"Invalid duplicate policy: {policy}")

    result = DuplicateAnalysisResult(policy=policy)

    # Level A: exact row duplicates.
    stats_a, detail_a = analyze_exact_row_duplicates(df)
    result.exact_duplicate_occurrences = stats_a["duplicate_occurrences"]
    result.rows_in_exact_duplicate_groups = stats_a["rows_in_duplicate_groups"]
    result.exact_duplicate_groups = stats_a["duplicate_groups"]
    result.exact_duplicate_group_sizes = stats_a["top_group_sizes"]
    result.exact_duplicate_detail = detail_a

    # Level B: duplicate invoice lines.
    stats_b = analyze_duplicate_invoice_lines(df)
    result.invoices_with_repeated_lines = stats_b["invoices_with_repeated_lines"]
    result.repeated_line_groups = stats_b["repeated_line_groups"]

    # Level C: cross-worksheet duplicates.
    stats_c, detail_c = analyze_cross_worksheet_duplicates(df)
    result.cross_worksheet_exact_matches = stats_c["exact_matching_records"]
    result.common_invoices = stats_c["common_invoices"]
    result.cross_worksheet_detail = detail_c

    # Level D: full invoice comparison.
    stats_d = compare_full_invoices(df)
    result.fully_identical_invoices = stats_d["fully_identical_invoices"]
    result.invoices_with_differences = stats_d["invoices_with_differences"]
    result.differing_invoice_ids = stats_d["differing_invoice_ids"]
    # Reconcile common_invoices count from level D if available.
    if stats_d["common_invoices"]:
        result.common_invoices = stats_d["common_invoices"]

    # Apply removal policy if requested.
    confirmed_invoices: Optional[set] = None
    if policy == POLICY_REMOVE_CONFIRMED_CROSS_SHEET:
        # Only fully identical cross-sheet invoices are eligible for removal.
        if result.fully_identical_invoices > 0:
            # Build the set of fully identical invoices.
            confirmed_invoices = _fully_identical_invoice_ids(df)

    if apply_removal and policy != POLICY_KEEP_ALL:
        df, result = apply_removal_policy(df, result, cross_sheet_confirmed_invoices=confirmed_invoices)

    return df, result


def _fully_identical_invoice_ids(df: pd.DataFrame) -> set:
    """Return invoice ids that are fully identical across all sheets they appear in."""
    if SOURCE_SHEET_COLUMN not in df.columns or "invoice" not in df.columns:
        return set()
    fields = [c for c in ORIGINAL_TRANSACTION_FIELDS if c in df.columns]
    sheets = df[SOURCE_SHEET_COLUMN].dropna().unique()
    invoice_sheets: dict[str, set] = {}
    for sheet in sheets:
        invoice_sheets[sheet] = set(
            df[df[SOURCE_SHEET_COLUMN] == sheet]["invoice"].astype(str).unique()
        )
    all_invoices = set().union(*invoice_sheets.values()) if invoice_sheets else set()
    common_invoices = {
        inv for inv in all_invoices
        if sum(inv in s for s in invoice_sheets.values()) > 1
    }
    identical: set = set()
    for invoice in common_invoices:
        signatures = []
        for sheet in sheets:
            subset = df[
                (df[SOURCE_SHEET_COLUMN] == sheet)
                & (df["invoice"].astype(str) == invoice)
            ]
            signatures.append(_line_tuples(subset, fields))
        if all(s == signatures[0] for s in signatures):
            identical.add(str(invoice))
    return identical
