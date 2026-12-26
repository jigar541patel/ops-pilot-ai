"""Business analytics package for OpsPilot AI.

This package provides read-only, deterministic analytics functions over the
persisted ``transactions`` table. All functions accept a SQLAlchemy
``Session`` and return plain Python dictionaries/lists.

Modules:
    - constants        : shared constants and labels
    - revenue          : revenue and sales totals
    - trends           : monthly sales trends
    - products         : product-level analytics
    - countries        : country-wise sales analytics
    - customers        : customer purchase analytics
    - duplicates       : duplicate and cancellation analytics
    - service          : unified service layer over all modules

No LLM, LangGraph, or RAG dependencies are used.
"""

from __future__ import annotations

from .constants import (
    DEFAULT_CURRENCY,
    DEFAULT_INCLUDE_CANCELLATIONS,
    DEFAULT_SEARCH_LIMIT,
    DEFAULT_TOP_LIMIT,
    MONETARY_ROUND_DECIMALS,
    MONETARY_TOLERANCE,
    PRODUCT_ID_COLUMN,
    TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_NORMAL_SALE,
    TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    TYPE_UNCLASSIFIED,
    TYPE_ZERO_PRICE_TRANSACTION,
    VALID_TRANSACTION_TYPES,
)

__all__ = [
    "DEFAULT_CURRENCY",
    "DEFAULT_INCLUDE_CANCELLATIONS",
    "DEFAULT_SEARCH_LIMIT",
    "DEFAULT_TOP_LIMIT",
    "MONETARY_ROUND_DECIMALS",
    "MONETARY_TOLERANCE",
    "PRODUCT_ID_COLUMN",
    "TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE",
    "TYPE_CANCELLATION_CANDIDATE",
    "TYPE_NORMAL_SALE",
    "TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE",
    "TYPE_UNCLASSIFIED",
    "TYPE_ZERO_PRICE_TRANSACTION",
    "VALID_TRANSACTION_TYPES",
]
