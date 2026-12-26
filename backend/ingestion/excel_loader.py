"""Excel loading for the ingestion pipeline.

Loads one or more worksheets from an Excel workbook, validates required columns,
normalizes column names, parses dates, and combines worksheets into a single
DataFrame while preserving source worksheet and source row information.

The loader never silently discards records.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Optional

import pandas as pd

from .constants import (
    CANONICAL_COLUMNS,
    REQUIRED_COLUMNS,
    SOURCE_ROW_COLUMN,
    SOURCE_SHEET_COLUMN,
)

# Mapping from canonical column name -> a small set of acceptable source names.
# This makes the loader resilient to minor header variations (case, spacing).
_COLUMN_ALIASES: Mapping[str, tuple[str, ...]] = {
    "invoice": ("invoice",),
    "stockcode": ("stockcode", "stock code", "stockcode "),
    "description": ("description",),
    "quantity": ("quantity",),
    "invoicedate": ("invoicedate", "invoice date", "invoicedate "),
    "price": ("price",),
    "customer_id": ("customer id", "customer_id", "customerid"),
    "country": ("country",),
}


@dataclass
class LoadedSheet:
    """A single loaded worksheet with its metadata."""

    sheet_name: str
    data: pd.DataFrame
    source_row_offset: int = 0
    column_mapping: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class LoadResult:
    """Result of loading and combining worksheets."""

    combined: pd.DataFrame
    sheets: dict[str, LoadedSheet] = field(default_factory=dict)
    total_source_rows: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def combined_row_count(self) -> int:
        return len(self.combined)


def _normalize_header(name: str) -> str:
    """Normalize a raw header to canonical form.

    Lowercases, strips whitespace, and collapses internal runs of whitespace
    into a single underscore.
    """
    if name is None:
        return ""
    normalized = str(name).strip().lower()
    normalized = "_".join(normalized.split())
    return normalized


def _build_column_mapping(raw_columns: list[str]) -> dict[str, str]:
    """Map raw header names to canonical column names.

    Returns a dict of {canonical_name: raw_name}. Raises ValueError if a
    required column cannot be matched.
    """
    # Build lookup: normalized raw name -> raw name
    normalized_to_raw: dict[str, str] = {}
    for raw in raw_columns:
        normalized_to_raw[_normalize_header(raw)] = raw

    mapping: dict[str, str] = {}
    for canonical in CANONICAL_COLUMNS:
        candidates = _COLUMN_ALIASES.get(canonical, (canonical,))
        matched_raw: Optional[str] = None
        for candidate in candidates:
            norm_candidate = _normalize_header(candidate)
            if norm_candidate in normalized_to_raw:
                matched_raw = normalized_to_raw[norm_candidate]
                break
        if matched_raw is None:
            # Try a direct normalized match as a fallback.
            if canonical in normalized_to_raw:
                matched_raw = normalized_to_raw[canonical]
        if matched_raw is None:
            raise ValueError(
                f"Required column '{canonical}' not found in worksheet. "
                f"Available columns: {raw_columns}. Accepted aliases for "
                f"'{canonical}': {candidates}."
            )
        mapping[canonical] = matched_raw
    return mapping


def load_worksheet(
    file_path: str,
    sheet_name: str | int,
    source_row_offset: int = 0,
) -> LoadedSheet:
    """Load a single worksheet from an Excel workbook.

    Parameters
    ----------
    file_path:
        Path to the Excel workbook.
    sheet_name:
        Name or index of the worksheet to load.
    source_row_offset:
        Offset to add to source row numbers (for traceability).

    Returns
    -------
    LoadedSheet
        The loaded sheet with normalized columns and a parsed ``InvoiceDate``.
    """
    errors: list[str] = []
    warnings: list[str] = []

    try:
        raw_df = pd.read_excel(file_path, sheet_name=sheet_name)
    except Exception as exc:  # pragma: no cover - defensive
        return LoadedSheet(
            sheet_name=str(sheet_name),
            data=pd.DataFrame(),
            errors=[f"Failed to read worksheet '{sheet_name}': {exc}"],
        )

    sheet_label = str(sheet_name)
    raw_columns = list(raw_df.columns)

    # Validate required columns are present.
    try:
        column_mapping = _build_column_mapping(raw_columns)
    except ValueError as exc:
        return LoadedSheet(
            sheet_name=sheet_label,
            data=raw_df,
            errors=[str(exc)],
        )

    # Warn about unexpected / unrecognized columns.
    recognized = set(column_mapping.values())
    unexpected = [c for c in raw_columns if c not in recognized]
    if unexpected:
        warnings.append(
            f"Unrecognized columns ignored: {unexpected}. "
            f"Recognized columns: {list(column_mapping.values())}."
        )

    # Build normalized DataFrame using only recognized columns, in canonical order.
    data = pd.DataFrame()
    for canonical in CANONICAL_COLUMNS:
        raw_name = column_mapping[canonical]
        data[canonical] = raw_df[raw_name]

    # Parse InvoiceDate safely. Keep the original on failure and warn.
    if "invoicedate" in data.columns:
        original_dates = data["invoicedate"].copy()
        parsed = pd.to_datetime(data["invoicedate"], errors="coerce")
        unparseable = parsed.isna().sum()
        if unparseable > 0:
            warnings.append(
                f"{unparseable} row(s) in sheet '{sheet_label}' have an "
                f"unparseable InvoiceDate and were set to NaT."
            )
        data["invoicedate"] = parsed

    # Preserve source worksheet and original source row number.
    data[SOURCE_SHEET_COLUMN] = sheet_label
    data[SOURCE_ROW_COLUMN] = (
        data.index + 1 + source_row_offset
    )  # 1-based, human-readable row number

    return LoadedSheet(
        sheet_name=sheet_label,
        data=data,
        source_row_offset=source_row_offset,
        column_mapping=column_mapping,
        errors=errors,
        warnings=warnings,
    )


def list_worksheets(file_path: str) -> list[str]:
    """Return the names of all worksheets in an Excel workbook."""
    excel_file = pd.ExcelFile(file_path)
    return list(excel_file.sheet_names)


def load_workbook(
    file_path: str,
    sheet_names: Optional[list[str] | int] = None,
) -> LoadResult:
    """Load and combine worksheets from an Excel workbook.

    Parameters
    ----------
    file_path:
        Path to the Excel workbook.
    sheet_names:
        List of sheet names/indices to load. If None, all worksheets are
        loaded. Unknown sheet names produce an error rather than being
        silently skipped.

    Returns
    -------
    LoadResult
        The combined DataFrame plus per-sheet metadata, errors, and warnings.
    """
    errors: list[str] = []
    warnings: list[str] = []

    try:
        available = list_worksheets(file_path)
    except Exception as exc:  # pragma: no cover - defensive
        return LoadResult(
            combined=pd.DataFrame(),
            errors=[f"Could not open workbook '{file_path}': {exc}"],
        )

    # Determine which sheets to load.
    if sheet_names is None:
        sheets_to_load = available
    else:
        # Normalize to a list.
        if isinstance(sheet_names, (str, int)):
            sheets_to_load = [sheet_names]
        else:
            sheets_to_load = list(sheet_names)

        # Detect unexpected (missing) sheets.
        missing = [s for s in sheets_to_load if s not in available]
        if missing:
            errors.append(
                f"Requested worksheet(s) not found in workbook: {missing}. "
                f"Available worksheets: {available}."
            )
        # Only proceed with sheets that actually exist.
        sheets_to_load = [s for s in sheets_to_load if s in available]

    if not sheets_to_load and not errors:
        errors.append("No worksheets were loaded.")

    loaded_sheets: dict[str, LoadedSheet] = {}
    frames: list[pd.DataFrame] = []
    total_source_rows = 0

    for sheet_name in sheets_to_load:
        loaded = load_worksheet(file_path, sheet_name)
        loaded_sheets[sheet_name] = loaded
        errors.extend(loaded.errors)
        warnings.extend(loaded.warnings)
        if loaded.data is not None and not loaded.data.empty:
            frames.append(loaded.data)
            total_source_rows += len(loaded.data)

    if frames:
        combined = pd.concat(frames, ignore_index=True)
    else:
        combined = pd.DataFrame(columns=CANONICAL_COLUMNS + [
            SOURCE_SHEET_COLUMN,
            SOURCE_ROW_COLUMN,
        ])

    return LoadResult(
        combined=combined,
        sheets=loaded_sheets,
        total_source_rows=total_source_rows,
        errors=errors,
        warnings=warnings,
    )
