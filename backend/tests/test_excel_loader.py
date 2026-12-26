"""Tests for the Excel loader module."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.ingestion.excel_loader import (
    LoadResult,
    _build_column_mapping,
    _normalize_header,
    list_worksheets,
    load_worksheet,
    load_workbook,
)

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
    """Write an xlsx file with {sheet_name: DataFrame} and return its path."""
    import openpyxl

    path = tmp_path / "test.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)
    return str(path)


def _base_df(n=3):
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


def test_normalize_header():
    assert _normalize_header("Invoice") == "invoice"
    assert _normalize_header("Customer ID") == "customer_id"
    assert _normalize_header("  Invoice Date  ") == "invoice_date"
    assert _normalize_header("Stock Code") == "stock_code"


def test_build_column_mapping_standard():
    mapping = _build_column_mapping(COLUMNS)
    assert mapping["invoice"] == "Invoice"
    assert mapping["customer_id"] == "Customer ID"
    assert mapping["invoicedate"] == "InvoiceDate"


def test_build_column_mapping_missing_required():
    with pytest.raises(ValueError, match="Required column"):
        _build_column_mapping(["Invoice", "StockCode", "Description"])


def test_load_workbook_multiple_sheets(tmp_path):
    path = _write_xlsx(
        tmp_path,
        {SHEET_1: _base_df(2), SHEET_2: _base_df(3)},
    )
    result = load_workbook(path)
    assert isinstance(result, LoadResult)
    assert not result.errors, result.errors
    assert set(result.sheets.keys()) == {SHEET_1, SHEET_2}
    assert result.total_source_rows == 5
    assert result.combined_row_count == 5
    assert "source_sheet" in result.combined.columns
    assert "source_row" in result.combined.columns
    assert result.combined["source_sheet"].nunique() == 2


def test_source_worksheet_preserved(tmp_path):
    path = _write_xlsx(tmp_path, {SHEET_1: _base_df(2)})
    result = load_workbook(path)
    assert (result.combined["source_sheet"] == SHEET_1).all()
    assert list(result.combined["source_row"]) == [1, 2]


def test_invoice_date_parsed(tmp_path):
    df = pd.DataFrame(
        {
            "Invoice": ["INV0", "INV1"],
            "StockCode": ["SC0", "SC1"],
            "Description": ["Item 0", "Item 1"],
            "Quantity": [1, 2],
            "InvoiceDate": ["2010-01-01", "not-a-date"],
            "Price": [10.0, 20.0],
            "Customer ID": [1.0, 2.0],
            "Country": ["UK", "UK"],
        }
    )
    path = _write_xlsx(tmp_path, {SHEET_1: df})
    result = load_workbook(path)
    assert pd.isna(result.combined.loc[1, "invoicedate"])
    assert pd.notna(result.combined.loc[0, "invoicedate"])
    assert result.warnings, "expected a warning about unparseable date"


def test_unexpected_worksheet_error(tmp_path):
    path = _write_xlsx(tmp_path, {SHEET_1: _base_df(2)})
    result = load_workbook(path, sheet_names=["Nonexistent Sheet"])
    assert result.errors, "expected error for missing worksheet"
    assert result.combined.empty


def test_schema_mismatch_detected(tmp_path):
    """A sheet missing a required column should produce an error."""
    bad = _base_df(2).drop(columns=["Price"])
    path = _write_xlsx(tmp_path, {SHEET_1: bad})
    result = load_workbook(path)
    assert result.errors, "expected error for missing required column"


def test_combines_into_single_dataframe(tmp_path):
    path = _write_xlsx(
        tmp_path, {SHEET_1: _base_df(2), SHEET_2: _base_df(2)}
    )
    result = load_workbook(path)
    assert result.combined_row_count == 4
    assert isinstance(result.combined, pd.DataFrame)


def test_list_worksheets(tmp_path):
    path = _write_xlsx(tmp_path, {SHEET_1: _base_df(1), SHEET_2: _base_df(1)})
    sheets = list_worksheets(path)
    assert set(sheets) == {SHEET_1, SHEET_2}


def test_loader_does_not_silently_drop_rows(tmp_path):
    path = _write_xlsx(tmp_path, {SHEET_1: _base_df(10), SHEET_2: _base_df(10)})
    result = load_workbook(path)
    assert result.total_source_rows == 20
    assert result.combined_row_count == 20
