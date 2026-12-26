"""Tests for the ingestion pipeline orchestrator."""

from __future__ import annotations

import json
import os

import pandas as pd
import pytest

from backend.ingestion.constants import (
    DEFAULT_DUPLICATE_POLICY,
    POLICY_REMOVE_CONFIRMED_CROSS_SHEET,
)
from backend.ingestion.ingestion_pipeline import IngestionPipeline, run_pipeline

SHEET_1 = "Year 2009-2010"
SHEET_2 = "Year 2010-2011"
COLUMNS = [
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
]


def _write_xlsx(tmp_path, sheets):
    path = tmp_path / "test.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)
    return str(path)


def _base_df(n):
    return pd.DataFrame(
        {
            "Invoice": [f"INV{i}" for i in range(n)],
            "StockCode": [f"SC{i}" for i in range(n)],
            "Description": [f"Item {i}" for i in range(n)],
            "Quantity": [(i % 3) + 1 for i in range(n)],
            "InvoiceDate": pd.to_datetime(["2010-01-01"] * n),
            "Price": [10.0] * n,
            "Customer ID": [float(i + 1) for i in range(n)],
            "Country": ["UK"] * n,
        }
    )


def test_run_pipeline_dry_run_produces_report(tmp_path):
    source = _write_xlsx(tmp_path, {SHEET_1: _base_df(5), SHEET_2: _base_df(5)})
    reports_dir = tmp_path / "reports"

    result = run_pipeline(
        source_file=source,
        reports_dir=str(reports_dir),
        duplicate_policy=DEFAULT_DUPLICATE_POLICY,
        dry_run=True,
    )

    assert result.status == "success"
    assert result.original_row_count == 10
    assert result.combined_row_count == 10
    assert result.processed_row_count == 10
    assert result.report_path is not None
    assert os.path.exists(result.report_path)

    # Report is valid JSON with expected keys.
    with open(result.report_path) as f:
        report = json.load(f)
    for key in (
        "batch_id",
        "execution_timestamp",
        "source_file",
        "source_worksheets",
        "original_row_count",
        "combined_row_count",
        "processed_row_count",
        "duplicate_statistics",
        "classification_statistics",
        "validation",
        "database_insertion_statistics",
        "removed_records",
        "status",
    ):
        assert key in report, f"missing key: {key}"
    assert report["status"] == "success"
    assert not report["database_insertion_statistics"]["persisted"]


def test_profile_only_short_circuits(tmp_path):
    source = _write_xlsx(tmp_path, {SHEET_1: _base_df(3)})
    result = run_pipeline(
        source_file=source,
        duplicate_policy=DEFAULT_DUPLICATE_POLICY,
        profile_only=True,
        dry_run=True,
    )
    assert result.status == "success"
    assert result.processed_row_count == 3
    assert result.validation is None


def test_validate_only_runs(tmp_path):
    source = _write_xlsx(tmp_path, {SHEET_1: _base_df(3)})
    result = run_pipeline(
        source_file=source,
        duplicate_policy=DEFAULT_DUPLICATE_POLICY,
        validate_only=True,
        dry_run=True,
    )
    assert result.status == "success"
    assert result.validation is not None
    assert result.validation.passed is True


def test_duplicate_policy_keep_all_removes_nothing(tmp_path):
    source = _write_xlsx(tmp_path, {SHEET_1: _base_df(4)})
    result = run_pipeline(
        source_file=source,
        duplicate_policy=DEFAULT_DUPLICATE_POLICY,
        dry_run=True,
    )
    assert result.status == "success"
    assert result.rejected_row_count == 0
    assert result.removed_records == []


def test_remove_confirmed_cross_sheet_policy(tmp_path):
    # Identical invoice across both sheets -> confirmed duplicate.
    rows = [
        ["INV1", "SC1", "W", 2, "2010-01-01", 10.0, 1.0, "UK"],
        ["INV1", "SC1", "W", 2, "2010-01-01", 10.0, 1.0, "UK"],
        ["INV1", "SC1", "W", 2, "2010-01-01", 10.0, 1.0, "UK"],
        ["INV1", "SC1", "W", 2, "2010-01-01", 10.0, 1.0, "UK"],
    ]
    df1 = pd.DataFrame(rows, columns=COLUMNS)
    df2 = pd.DataFrame(rows, columns=COLUMNS)
    source = _write_xlsx(tmp_path, {SHEET_1: df1, SHEET_2: df2})

    result = run_pipeline(
        source_file=source,
        duplicate_policy=POLICY_REMOVE_CONFIRMED_CROSS_SHEET,
        dry_run=True,
    )
    assert result.status == "success"
    # Fully identical across sheets: one copy per sheet kept, rest removed.
    assert result.processed_row_count == 2
    assert result.rejected_row_count == 6
    assert len(result.removed_records) == 6
    assert all(
        r["duplicate_level"] == "cross_sheet_invoice" for r in result.removed_records
    )


def test_invalid_duplicate_policy_raises():
    with pytest.raises(ValueError, match="Invalid duplicate policy"):
        IngestionPipeline(duplicate_policy="BOGUS")
