"""SQLAlchemy ORM models for the ingestion pipeline.

Defines the ``transactions`` table used to persist ingested Online Retail II
records. The schema preserves source traceability, classification fields, and
ingestion batch metadata.
"""

from __future__ import annotations

import datetime as dt
from typing import Optional

from sqlalchemy import (
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all ORM models."""


class Transaction(Base):
    """A single ingested transaction line."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Source traceability.
    source_sheet: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source_row: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Original transaction fields (preserved as strings/numerics).
    invoice: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    stockcode: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quantity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    invoicedate: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True, index=True)
    price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    customer_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Derived fields.
    line_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    invoice_date: Mapped[Optional[dt.date]] = mapped_column(String(20), nullable=True)
    invoice_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    invoice_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Classification fields.
    transaction_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    is_cancellation_candidate: Mapped[Optional[bool]] = mapped_column(Integer, nullable=True)
    is_accounting_adjustment_candidate: Mapped[Optional[bool]] = mapped_column(Integer, nullable=True)
    is_operational_adjustment_candidate: Mapped[Optional[bool]] = mapped_column(Integer, nullable=True)
    classification_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Ingestion batch metadata.
    ingestion_batch_id: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True
    )
    ingestion_timestamp: Mapped[Optional[dt.datetime]] = mapped_column(
        DateTime, nullable=True, default=lambda: dt.datetime.now(dt.UTC)
    )

    __table_args__ = (
        Index("ix_transactions_invoice_date", "invoice", "invoicedate"),
        Index("ix_transactions_customer_date", "customer_id", "invoicedate"),
        Index("ix_transactions_batch", "ingestion_batch_id"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Transaction(invoice={self.invoice!r}, stockcode={self.stockcode!r})>"


# Expose for convenience.
__all__ = ["Base", "Transaction"]
