"""Tests for the duplicate analyzer module."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.ingestion.duplicate_analyzer import (
    POLICY_KEEP_ALL,
    POLICY_REMOVE_CONFIRMED_CROSS_SHEET,
    analyze_cross_worksheet_duplicates,
    analyze_duplicate_invoice_lines,
    analyze_exact_row_duplicates,
    compare_full_invoices,
    run_duplicate_analysis,
)

FIELDS = [
    "invoice",
    "stockcode",
    "description",
    "quantity",
    "invoicedate",
    "price",
    "customer_id",
    "country",
]


def _df(rows, sheets=None):
    df = pd.DataFrame(rows, columns=FIELDS + ["source_sheet", "source_row"])
    if sheets is not None:
        df["source_sheet"] = sheets
    return df


def _row(inv, sc, desc, qty, price, cust, sheet, row, date="2010-01-01"):
    return [inv, sc, desc, qty, date, price, cust, "UK", sheet, row]


def test_exact_row_duplicates_detected():
    rows = [
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 1),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 2),  # exact duplicate
        _row("INV2", "SC1", "W", 2, 10.0, "C1", "S1", 3),
    ]
    df = _df(rows, sheets=["S1"] * 3)
    stats, detail = analyze_exact_row_duplicates(df)
    assert stats["duplicate_occurrences"] == 1
    assert stats["rows_in_duplicate_groups"] == 2
    assert stats["duplicate_groups"] == 1


def test_duplicate_invoice_lines_within_invoice():
    rows = [
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 1),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 2),  # repeated line in same invoice
        _row("INV1", "SC2", "W2", 1, 5.0, "C1", "S1", 3),
    ]
    df = _df(rows, sheets=["S1"] * 3)
    stats = analyze_duplicate_invoice_lines(df)
    assert stats["invoices_with_repeated_lines"] == 1
    assert stats["repeated_line_groups"] == 1


def test_cross_worksheet_duplicates():
    rows = [
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 1),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S2", 1),  # same record in both sheets
        _row("INV2", "SC1", "W", 2, 10.0, "C1", "S1", 2),
    ]
    df = _df(rows, sheets=["S1", "S2", "S1"])
    stats, detail = analyze_cross_worksheet_duplicates(df)
    assert stats["exact_matching_records"] == 1
    assert stats["common_invoices"] == 1


def test_full_invoice_comparison_identical():
    rows = [
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 1),
        _row("INV1", "SC2", "W2", 1, 5.0, "C1", "S1", 2),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S2", 1),
        _row("INV1", "SC2", "W2", 1, 5.0, "C1", "S2", 2),
    ]
    df = _df(rows, sheets=["S1", "S1", "S2", "S2"])
    stats = compare_full_invoices(df)
    assert stats["fully_identical_invoices"] == 1
    assert stats["invoices_with_differences"] == 0


def test_full_invoice_comparison_different():
    rows = [
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 1),
        _row("INV1", "SC2", "W2", 1, 5.0, "C1", "S1", 2),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S2", 1),  # missing second line in S2
    ]
    df = _df(rows, sheets=["S1", "S1", "S2"])
    stats = compare_full_invoices(df)
    assert stats["fully_identical_invoices"] == 0
    assert stats["invoices_with_differences"] == 1
    assert "INV1" in stats["differing_invoice_ids"]


def test_keep_all_default_removes_nothing():
    rows = [
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 1),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 2),
    ]
    df = _df(rows, sheets=["S1"] * 2)
    deduped, result = run_duplicate_analysis(df, policy=POLICY_KEEP_ALL)
    assert len(deduped) == 2
    assert result.total_removed == 0


def test_remove_confirmed_cross_sheet_removes_duplicates():
    rows = [
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 1),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S1", 2),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S2", 1),
        _row("INV1", "SC1", "W", 2, 10.0, "C1", "S2", 2),
    ]
    df = _df(rows, sheets=["S1", "S1", "S2", "S2"])
    deduped, result = run_duplicate_analysis(
        df, policy=POLICY_REMOVE_CONFIRMED_CROSS_SHEET, apply_removal=True
    )
    # Fully identical across sheets: keep one per sheet => 2 rows remain (1 per sheet)
    assert result.total_removed == 2
    assert len(deduped) == 2
    # Every removal audited.
    assert len(result.removed_records) == 2
    assert all(bool(r.reason) for r in result.removed_records)


def test_default_policy_is_keep_all():
    from backend.ingestion.constants import DEFAULT_DUPLICATE_POLICY

    assert DEFAULT_DUPLICATE_POLICY == POLICY_KEEP_ALL
