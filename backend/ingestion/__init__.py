"""OpsPilot AI data ingestion package.

This package provides a modular, testable, and auditable data ingestion and
data-quality pipeline for the Online Retail II dataset.

Responsibilities are separated across modules:
    - excel_loader      : loading and combining source worksheets
    - data_profiler     : dataset profiling / data-quality report
    - transaction_classifier : rule-based transaction classification
    - data_cleaner      : conservative, configurable cleaning
    - duplicate_analyzer: multi-level duplicate analysis
    - data_validator    : pre-persistence validation
    - ingestion_pipeline: orchestrator + command-line entry point

Public API:
    run_pipeline        : execute the full ingestion pipeline
    IngestionResult     : result container produced by the pipeline
"""

from __future__ import annotations

from .constants import (
    CANONICAL_COLUMNS,
    DEFAULT_DUPLICATE_POLICY,
    DEFAULT_REPORTS_DIR,
    DEFAULT_SOURCE_FILE,
    REQUIRED_COLUMNS,
    VALID_DUPLICATE_POLICIES,
)
from .ingestion_pipeline import IngestionResult, run_pipeline

__all__ = [
    "CANONICAL_COLUMNS",
    "DEFAULT_DUPLICATE_POLICY",
    "DEFAULT_REPORTS_DIR",
    "DEFAULT_SOURCE_FILE",
    "IngestionResult",
    "REQUIRED_COLUMNS",
    "VALID_DUPLICATE_POLICIES",
    "run_pipeline",
]
