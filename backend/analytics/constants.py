"""Shared constants for the analytics module."""

from __future__ import annotations

# Default result limits for ranking functions.
DEFAULT_TOP_LIMIT = 10
DEFAULT_SEARCH_LIMIT = 20

# Default currency for recorded amounts (Online Retail II is UK-based).
DEFAULT_CURRENCY = "GBP"

# Number of decimal places used when rounding recorded monetary amounts.
MONETARY_ROUND_DECIMALS = 2

# Tolerance used when comparing floating-point monetary values in tests.
MONETARY_TOLERANCE = 1e-6

# Transaction type labels (mirrors ingestion.classifier constants for reuse).
TYPE_NORMAL_SALE = "NORMAL_SALE"
TYPE_CANCELLATION_CANDIDATE = "CANCELLATION_CANDIDATE"
TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE = "ACCOUNTING_ADJUSTMENT_CANDIDATE"
TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE = "OPERATIONAL_ADJUSTMENT_CANDIDATE"
TYPE_ZERO_PRICE_TRANSACTION = "ZERO_PRICE_TRANSACTION"
TYPE_UNCLASSIFIED = "UNCLASSIFIED"

# All valid transaction type labels.
VALID_TRANSACTION_TYPES = {
    TYPE_NORMAL_SALE,
    TYPE_CANCELLATION_CANDIDATE,
    TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE,
    TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE,
    TYPE_ZERO_PRICE_TRANSACTION,
    TYPE_UNCLASSIFIED,
}

# Boolean indicator column names (mirrors ingestion constants).
IS_CANCELLATION_CANDIDATE = "is_cancellation_candidate"
IS_ACCOUNTING_ADJUSTMENT_CANDIDATE = "is_accounting_adjustment_candidate"
IS_OPERATIONAL_ADJUSTMENT_CANDIDATE = "is_operational_adjustment_candidate"

# Default inclusion behaviour for cancellation candidates in analytics.
# Cancellation candidates are excluded by default in ranking/summary functions,
# so include_cancellations defaults to False.
DEFAULT_INCLUDE_CANCELLATIONS = False

# Primary product identifier column.
PRODUCT_ID_COLUMN = "stockcode"

# Customer ID column.
CUSTOMER_ID_COLUMN = "customer_id"

# Country column.
COUNTRY_COLUMN = "country"

# Monetary amount column.
LINE_AMOUNT_COLUMN = "line_amount"

# Date/time column used for date filtering and grouping.
INVOICE_DATE_COLUMN = "invoicedate"
