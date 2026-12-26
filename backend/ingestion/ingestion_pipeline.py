"""Ingestion pipeline orchestrator and command-line entry point.

Runs the full data ingestion and data-quality pipeline:

    load -> profile -> classify -> clean -> deduplicate -> validate -> persist

Produces an ingestion audit report (JSON) under ``data/reports/``.

Run with::

    python -m backend.ingestion.ingestion_pipeline [--help]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pandas as pd

from . import (
    DEFAULT_DUPLICATE_POLICY,
    DEFAULT_REPORTS_DIR,
    DEFAULT_SOURCE_FILE,
    VALID_DUPLICATE_POLICIES,
)
from .constants import POLICY_KEEP_ALL
from .data_cleaner import CleaningReport, clean_data
from .data_profiler import ProfileReport, profile_dataframe, report_to_markdown
from .data_validator import ValidationSummary, validate_dataframe
from .duplicate_analyzer import (
    DuplicateAnalysisResult,
    POLICY_REMOVE_CONFIRMED_CROSS_SHEET,
    run_duplicate_analysis,
)
from .excel_loader import LoadResult, load_workbook
from .transaction_classifier import (
    TYPE_NORMAL_SALE,
    classify_transactions,
    classification_summary,
)

# Optional database import. The pipeline must remain runnable without a
# live PostgreSQL database.
try:  # pragma: no cover - depends on environment
    from ..database.connection import get_session, init_db
    from ..database.repository import TransactionRepository

    _DB_AVAILABLE = True
except Exception:  # pragma: no cover - database optional
    _DB_AVAILABLE = False


@dataclass
class IngestionResult:
    """Complete result of a pipeline run."""

    batch_id: str
    execution_timestamp: str
    source_file: str
    source_worksheets: list[str] = field(default_factory=list)
    original_row_count: int = 0
    combined_row_count: int = 0
    processed_row_count: int = 0
    rejected_row_count: int = 0
    duplicate_statistics: dict = field(default_factory=dict)
    missing_value_statistics: dict = field(default_factory=dict)
    classification_statistics: dict = field(default_factory=dict)
    validation: Optional[ValidationSummary] = None
    database_insertion_statistics: dict = field(default_factory=dict)
    removed_records: list[dict] = field(default_factory=list)
    status: str = "success"
    error_message: Optional[str] = None
    report_path: Optional[str] = None

    def to_dict(self) -> dict:
        validation = None
        if self.validation is not None:
            validation = {
                "passed": self.validation.passed,
                "errors": self.validation.errors,
                "warnings": self.validation.warnings,
                "checks": self.validation.checks,
                "row_count": self.validation.row_count,
                "column_count": self.validation.column_count,
            }
        return {
            "batch_id": self.batch_id,
            "execution_timestamp": self.execution_timestamp,
            "source_file": self.source_file,
            "source_worksheets": self.source_worksheets,
            "original_row_count": self.original_row_count,
            "combined_row_count": self.combined_row_count,
            "processed_row_count": self.processed_row_count,
            "rejected_row_count": self.rejected_row_count,
            "duplicate_statistics": self.duplicate_statistics,
            "missing_value_statistics": self.missing_value_statistics,
            "classification_statistics": self.classification_statistics,
            "validation": validation,
            "database_insertion_statistics": self.database_insertion_statistics,
            "removed_records": self.removed_records,
            "status": self.status,
            "error_message": self.error_message,
        }


class IngestionPipeline:
    """Orchestrates the ingestion pipeline stages."""

    def __init__(
        self,
        *,
        source_file: Optional[str] = None,
        reports_dir: Optional[str] = None,
        duplicate_policy: Optional[str] = None,
        profile_only: bool = False,
        validate_only: bool = False,
        dry_run: bool = False,
        persist: bool = False,
    ) -> None:
        import os

        # Resolve defaults from environment variables (.env / shell), falling
        # back to the module-level constants. Command-line / explicit args win.
        self.source_file = source_file or os.getenv(
            "INGESTION_SOURCE_FILE", DEFAULT_SOURCE_FILE
        )
        self.reports_dir = reports_dir or os.getenv(
            "INGESTION_REPORTS_DIR", DEFAULT_REPORTS_DIR
        )
        resolved_policy = duplicate_policy or os.getenv(
            "INGESTION_DUPLICATE_POLICY", DEFAULT_DUPLICATE_POLICY
        )
        if resolved_policy not in VALID_DUPLICATE_POLICIES:
            raise ValueError(
                f"Invalid duplicate policy '{resolved_policy}'. "
                f"Valid: {sorted(VALID_DUPLICATE_POLICIES)}"
            )
        self.duplicate_policy = resolved_policy
        self.profile_only = profile_only
        self.validate_only = validate_only
        self.dry_run = dry_run
        self.persist = persist

        self.batch_id = str(uuid.uuid4())
        self.execution_timestamp = (
            dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
        )

    # ------------------------------------------------------------------ #
    # Pipeline stages
    # ------------------------------------------------------------------ #
    def load(self) -> LoadResult:
        print(f"[1/6] Loading workbook: {self.source_file}")
        result = load_workbook(self.source_file)
        if result.errors:
            for err in result.errors:
                print(f"  ERROR: {err}")
        if result.warnings:
            for warn in result.warnings:
                print(f"  WARN: {warn}")
        print(
            f"  Loaded {result.total_source_rows:,} source rows from "
            f"{len(result.sheets)} worksheet(s); combined: {result.combined_row_count:,}."
        )
        return result

    def profile(self, df: pd.DataFrame) -> ProfileReport:
        print("[2/6] Profiling data")
        report = profile_dataframe(df, include_classification=False)
        print(f"  {report.total_rows:,} rows x {report.total_columns} columns")
        print(
            f"  Missing values: {sum(report.missing_values.values()):,} across columns"
        )
        print(f"  Exact duplicate occurrences: {report.exact_duplicate_occurrences:,}")
        return report

    def classify(self, df: pd.DataFrame) -> pd.DataFrame:
        print("[3/6] Classifying transactions")
        classified = classify_transactions(df)
        summary = classification_summary(classified)
        print(f"  Normal sales: {summary['by_type'][TYPE_NORMAL_SALE]:,}")
        for label in (
            "CANCELLATION_CANDIDATE",
            "ACCOUNTING_ADJUSTMENT_CANDIDATE",
            "OPERATIONAL_ADJUSTMENT_CANDIDATE",
            "ZERO_PRICE_TRANSACTION",
            "UNCLASSIFIED",
        ):
            print(f"  {label}: {summary['by_type'][label]:,}")
        return classified

    def clean(self, df: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
        print("[4/6] Cleaning data")
        cleaned, report = clean_data(df)
        print(f"  Rows: {report.input_row_count:,} -> {report.output_row_count:,}")
        for t in report.transformations:
            print(f"  - {t}")
        for w in report.warnings:
            print(f"  WARN: {w}")
        return cleaned, report

    def deduplicate(
        self,
        df: pd.DataFrame,
        apply_removal: bool,
    ) -> tuple[pd.DataFrame, DuplicateAnalysisResult]:
        print(f"[5/6] Analyzing duplicates (policy: {self.duplicate_policy})")
        deduped, result = run_duplicate_analysis(
            df, policy=self.duplicate_policy, apply_removal=apply_removal
        )
        print(f"  Exact duplicate occurrences: {result.exact_duplicate_occurrences:,}")
        print(f"  Rows in duplicate groups: {result.rows_in_exact_duplicate_groups:,}")
        print(f"  Cross-worksheet exact matches: {result.cross_worksheet_exact_matches:,}")
        print(f"  Common invoices: {result.common_invoices:,}")
        print(
            f"  Fully identical invoices across sheets: {result.fully_identical_invoices:,}"
        )
        print(f"  Invoices with differences: {result.invoices_with_differences:,}")
        print(f"  Records removed: {result.total_removed:,}")
        return deduped, result

    def validate(
        self,
        df: pd.DataFrame,
        expected_row_count: Optional[int] = None,
    ) -> ValidationSummary:
        print("[6/6] Validating data")
        summary = validate_dataframe(df, expected_row_count=expected_row_count)
        print(f"  Validation passed: {summary.passed}")
        print(f"  Errors: {len(summary.errors)}; Warnings: {len(summary.warnings)}")
        return summary

    # ------------------------------------------------------------------ #
    # Reporting / persistence
    # ------------------------------------------------------------------ #
    def persist_to_database(
        self,
        df: pd.DataFrame,
    ) -> dict:
        stats: dict = {
            "persisted": False,
            "inserted": 0,
            "skipped": False,
            "batch_id": self.batch_id,
            "error": None,
        }
        if not self.persist:
            stats["reason"] = "persistence not requested (--persist not set)"
            return stats
        if not _DB_AVAILABLE:
            stats["error"] = "database module not available"
            stats["reason"] = "postgres unavailable; pipeline continues without persistence"
            print("  [DB] PostgreSQL not available; skipping persistence.")
            return stats

        print("[7/7] Persisting to PostgreSQL")
        try:
            init_db()
            with TransactionRepository() as repo:
                db_stats = repo.insert_dataframe(df, self.batch_id, skip_if_exists=True)
            stats.update(db_stats)
            stats["persisted"] = True
            print(
                f"  Inserted {db_stats['inserted']:,} rows (batch {self.batch_id}); "
                f"skipped={db_stats['skipped']}."
            )
        except Exception as exc:  # pragma: no cover - depends on environment
            stats["error"] = str(exc)
            stats["persisted"] = False
            print(f"  [DB] Persistence failed: {exc}")
        return stats

    def write_report(self, result: IngestionResult) -> str:
        """Write the ingestion audit report as JSON."""
        reports_dir = Path(self.reports_dir)
        reports_dir.mkdir(parents=True, exist_ok=True)
        safe_ts = self.execution_timestamp.replace(":", "-").replace(".", "-")
        file_name = f"ingestion_report_{self.batch_id[:8]}_{safe_ts}.json"
        report_path = reports_dir / file_name
        report_path.write_text(json.dumps(result.to_dict(), indent=2, default=str))
        return str(report_path)

    # ------------------------------------------------------------------ #
    # Full run
    # ------------------------------------------------------------------ #
    def run(self) -> IngestionResult:
        result = IngestionResult(
            batch_id=self.batch_id,
            execution_timestamp=self.execution_timestamp,
            source_file=self.source_file,
            status="running",
        )

        try:
            # Stage 1: load.
            load_result = self.load()
            result.source_worksheets = list(load_result.sheets.keys())
            result.original_row_count = load_result.total_source_rows
            result.combined_row_count = load_result.combined_row_count

            if load_result.errors:
                result.status = "failed"
                result.error_message = "; ".join(load_result.errors)
                self._finalize(result)
                return result

            df = load_result.combined

            # Stage 2: profile (always).
            profile_report = self.profile(df)
            result.missing_value_statistics = {
                "missing_values": profile_report.missing_values,
                "missing_percentages": profile_report.missing_percentages,
                "total_missing": sum(profile_report.missing_values.values()),
            }

            # --profile-only short-circuits after profiling.
            if self.profile_only:
                result.processed_row_count = len(df)
                result.status = "success"
                self._finalize(result)
                return result

            # Stage 3: classify.
            df = self.classify(df)
            result.classification_statistics = classification_summary(df)

            # --validate-only short-circuits: validate the classified frame.
            if self.validate_only:
                summary = self.validate(df, expected_row_count=result.combined_row_count)
                result.validation = summary
                result.processed_row_count = len(df)
                result.status = "success"
                self._finalize(result)
                return result

            # Stage 4: clean.
            df, cleaning_report = self.clean(df)

            # Stage 5: deduplicate.
            apply_removal = self.duplicate_policy != POLICY_KEEP_ALL
            df, dup_result = self.deduplicate(df, apply_removal=apply_removal)
            result.duplicate_statistics = dup_result.to_summary_dict()
            result.removed_records = dup_result.to_summary_dict()["removal_audit"][
                "removed_records"
            ]
            result.rejected_row_count = dup_result.total_removed

            # Stage 6: validate (compare to combined row count to detect loss).
            expected = result.combined_row_count
            summary = self.validate(df, expected_row_count=expected)
            result.validation = summary

            result.processed_row_count = len(df)

            # Stage 7: persist (unless dry-run).
            if not self.dry_run:
                db_stats = self.persist_to_database(df)
                result.database_insertion_statistics = db_stats
            else:
                result.database_insertion_statistics = {
                    "persisted": False,
                    "reason": "dry-run: no writes performed",
                    "batch_id": self.batch_id,
                }

            result.status = "success"
        except Exception as exc:  # pragma: no cover - defensive
            result.status = "failed"
            result.error_message = str(exc)
            raise
        finally:
            self._finalize(result)

        return result

    def _finalize(self, result: IngestionResult) -> None:
        result.report_path = self.write_report(result)
        print(f"\nIngestion audit report written to: {result.report_path}")
        print(f"Status: {result.status}")
        print(f"Batch ID: {result.batch_id}")


def run_pipeline(
    *,
    source_file: Optional[str] = None,
    reports_dir: Optional[str] = None,
    duplicate_policy: Optional[str] = None,
    profile_only: bool = False,
    validate_only: bool = False,
    dry_run: bool = False,
    persist: bool = False,
) -> IngestionResult:
    """Convenience function to run the ingestion pipeline."""
    pipeline = IngestionPipeline(
        source_file=source_file,
        reports_dir=reports_dir,
        duplicate_policy=duplicate_policy,
        profile_only=profile_only,
        validate_only=validate_only,
        dry_run=dry_run,
        persist=persist,
    )
    return pipeline.run()


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OpsPilot AI data ingestion pipeline"
    )
    parser.add_argument(
        "--source-file",
        default=DEFAULT_SOURCE_FILE,
        help="Path to the Excel workbook.",
    )
    parser.add_argument(
        "--reports-dir",
        default=DEFAULT_REPORTS_DIR,
        help="Directory for ingestion audit reports.",
    )
    parser.add_argument(
        "--duplicate-policy",
        default=DEFAULT_DUPLICATE_POLICY,
        choices=sorted(VALID_DUPLICATE_POLICIES),
        help="Duplicate handling policy.",
    )
    parser.add_argument(
        "--profile-only",
        action="store_true",
        help="Run loading and profiling only.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Run loading, classification, and validation only.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not persist to the database.",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Persist results to PostgreSQL.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    try:
        result = run_pipeline(
            source_file=args.source_file,
            reports_dir=args.reports_dir,
            duplicate_policy=args.duplicate_policy,
            profile_only=args.profile_only,
            validate_only=args.validate_only,
            dry_run=args.dry_run,
            persist=args.persist,
        )
    except Exception as exc:  # pragma: no cover - defensive
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 1

    if result.status != "success":
        print(f"Pipeline finished with status: {result.status}", file=sys.stderr)
        if result.error_message:
            print(f"Error: {result.error_message}", file=sys.stderr)
        return 1

    print("\nPipeline completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
