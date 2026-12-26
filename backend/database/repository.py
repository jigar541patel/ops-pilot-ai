"""Persistence layer for ingested transactions.

Provides batch insertion with transaction management and idempotent repeat
ingestion (same batch id is not inserted twice).
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Any, Optional

import pandas as pd

from sqlalchemy.orm import Session

from .connection import get_session, get_session_factory
from .models import Transaction


def _normalize_missing(value: Any) -> Any:
    """Convert pandas-missing sentinels (NaN, NaT, pd.NA) to Python None.

    SQLAlchemy/psycopg adapts ``float('nan')`` to the literal string ``'NaN'``
    and ``pd.NaT`` / ``pd.NA`` to their string forms when binding to text
    columns, silently corrupting missing values. Missing values must be stored
    as SQL NULL so that ``IS NULL`` queries and optional-field semantics work
    correctly.
    """
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    # ``math.isnan`` only applies to floats; ``pd.isna`` above already catches
    # NaN/NaT/pd.NA for most types. This is a defensive fallback for numpy
    # scalars that ``pd.isna`` might return as a 0-d array.
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _normalize_record(record: dict) -> dict:
    """Return a copy of ``record`` with all missing values normalized to None."""
    return {key: _normalize_missing(val) for key, val in record.items()}


class TransactionRepository:
    """Repository for persisting and querying transactions."""

    def __init__(self, session: Optional[Session] = None):
        self._session = session or get_session()
        self._owns_session = session is None

    def __enter__(self) -> "TransactionRepository":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_session:
            self._session.close()

    def batch_exists(self, batch_id: str) -> bool:
        """Return True if a batch with the given id already has rows."""
        return (
            self._session.query(Transaction)
            .filter_by(ingestion_batch_id=batch_id)
            .limit(1)
            .count()
            > 0
        )

    def insert_batch(
        self,
        rows: list[dict],
        batch_id: str,
        *,
        skip_if_exists: bool = True,
    ) -> dict:
        """Insert a batch of transaction rows using bulk insertion.

        Parameters
        ----------
        rows:
            List of row dicts keyed by Transaction column names.
        batch_id:
            Ingestion batch id (stored on every row).
        skip_if_exists:
            If True and the batch already exists, no rows are inserted and
            ``inserted`` is 0.

        Returns
        -------
        dict
            Statistics: inserted count, skipped flag, batch_id.
        """
        stats = {
            "batch_id": batch_id,
            "inserted": 0,
            "skipped": False,
            "error": None,
        }

        if skip_if_exists and self.batch_exists(batch_id):
            stats["skipped"] = True
            return stats

        try:
            for row in rows:
                row = _normalize_record(dict(row))
                row["ingestion_batch_id"] = batch_id
                if "ingestion_timestamp" not in row or row["ingestion_timestamp"] is None:
                    row["ingestion_timestamp"] = dt.datetime.now(dt.UTC)
                # Normalize booleans to 0/1 integers for storage.
                for bool_col in (
                    "is_cancellation_candidate",
                    "is_accounting_adjustment_candidate",
                    "is_operational_adjustment_candidate",
                ):
                    if bool_col in row and row[bool_col] is not None:
                        row[bool_col] = int(bool(row[bool_col]))
                self._session.add(Transaction(**row))
            self._session.commit()
            stats["inserted"] = len(rows)
        except Exception as exc:  # noqa: BLE001 - rollback and report
            self._session.rollback()
            stats["error"] = str(exc)
            raise

        return stats

    def insert_dataframe(
        self,
        df,
        batch_id: str,
        *,
        skip_if_exists: bool = True,
    ) -> dict:
        """Insert all rows of a DataFrame as a batch.

        Uses SQLAlchemy bulk insert for efficiency rather than one row at a
        time.
        """
        from sqlalchemy import insert

        stats = {
            "batch_id": batch_id,
            "inserted": 0,
            "skipped": False,
            "error": None,
        }

        if skip_if_exists and self.batch_exists(batch_id):
            stats["skipped"] = True
            return stats

        records = df.to_dict(orient="records")
        records = [_normalize_record(rec) for rec in records]

        now = dt.datetime.now(dt.UTC)
        for rec in records:
            rec["ingestion_batch_id"] = batch_id
            if rec.get("ingestion_timestamp") is None:
                rec["ingestion_timestamp"] = now
            for bool_col in (
                "is_cancellation_candidate",
                "is_accounting_adjustment_candidate",
                "is_operational_adjustment_candidate",
            ):
                if bool_col in rec and rec[bool_col] is not None:
                    rec[bool_col] = int(bool(rec[bool_col]))

        try:
            # Bulk insert: execute many values in one statement.
            self._session.execute(insert(Transaction), records)
            self._session.commit()
            stats["inserted"] = len(records)
        except Exception as exc:  # noqa: BLE001
            self._session.rollback()
            stats["error"] = str(exc)
            raise

        return stats

    def count_by_batch(self, batch_id: str) -> int:
        return self._session.query(Transaction).filter_by(ingestion_batch_id=batch_id).count()

    def total_count(self) -> int:
        return self._session.query(Transaction).count()
