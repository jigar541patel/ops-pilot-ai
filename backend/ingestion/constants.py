"""Shared constants for the ingestion module."""

# Canonical (normalized) column names used throughout the pipeline.
CANONICAL_COLUMNS = [
    "invoice",
    "stockcode",
    "description",
    "quantity",
    "invoicedate",
    "price",
    "customer_id",
    "country",
]

# Columns that must be present as headers in the source worksheets.
REQUIRED_COLUMNS = set(CANONICAL_COLUMNS)

# Columns whose *values* are optional (may be null) but whose header must exist.
OPTIONAL_VALUE_COLUMNS = {"description", "customer_id"}

# Columns treated as mandatory (must be present and non-null after loading).
MANDATORY_VALUE_COLUMNS = (
    set(CANONICAL_COLUMNS) - OPTIONAL_VALUE_COLUMNS
)

# Source tracking columns added by the loader.
SOURCE_SHEET_COLUMN = "source_sheet"
SOURCE_ROW_COLUMN = "source_row"

# Classification boolean columns.
IS_CANCELLATION_CANDIDATE = "is_cancellation_candidate"
IS_ACCOUNTING_ADJUSTMENT_CANDIDATE = "is_accounting_adjustment_candidate"
IS_OPERATIONAL_ADJUSTMENT_CANDIDATE = "is_operational_adjustment_candidate"

# Derived / cleaned columns.
LINE_AMOUNT_COLUMN = "line_amount"
INVOICE_DATE_COLUMN = "invoice_date"
INVOICE_YEAR_COLUMN = "invoice_year"
INVOICE_MONTH_COLUMN = "invoice_month"

# Classification columns.
TRANSACTION_TYPE_COLUMN = "transaction_type"
CLASSIFICATION_REASON_COLUMN = "classification_reason"

# Transaction type labels.
TYPE_NORMAL_SALE = "NORMAL_SALE"
TYPE_CANCELLATION_CANDIDATE = "CANCELLATION_CANDIDATE"
TYPE_ACCOUNTING_ADJUSTMENT_CANDIDATE = "ACCOUNTING_ADJUSTMENT_CANDIDATE"
TYPE_OPERATIONAL_ADJUSTMENT_CANDIDATE = "OPERATIONAL_ADJUSTMENT_CANDIDATE"
TYPE_ZERO_PRICE_TRANSACTION = "ZERO_PRICE_TRANSACTION"
TYPE_UNCLASSIFIED = "UNCLASSIFIED"

# Duplicate handling policies.
POLICY_KEEP_ALL = "KEEP_ALL"
POLICY_REMOVE_CONFIRMED_CROSS_SHEET = "REMOVE_CONFIRMED_CROSS_SHEET_DUPLICATES"
POLICY_CUSTOM = "CUSTOM"

VALID_DUPLICATE_POLICIES = {
    POLICY_KEEP_ALL,
    POLICY_REMOVE_CONFIRMED_CROSS_SHEET,
    POLICY_CUSTOM,
}

DEFAULT_DUPLICATE_POLICY = POLICY_KEEP_ALL

# Cancellation invoice prefix.
CANCELLATION_PREFIX = "C"

# Accounting adjustment keyword (case-insensitive substring match).
ACCOUNTING_ADJUSTMENT_KEYWORD = "bad debt"

# Default source file path (relative to project root).
DEFAULT_SOURCE_FILE = "data/raw/online_retail_II.xlsx"

# Default reports directory.
DEFAULT_REPORTS_DIR = "data/reports"
