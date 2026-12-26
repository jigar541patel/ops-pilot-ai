"""Database connection management.

Reads PostgreSQL connection settings from environment variables (never
hardcodes credentials). Builds a SQLAlchemy engine and session factory.

If PostgreSQL is unavailable, the rest of the processing/validation pipeline
remains runnable; callers should handle connection errors gracefully.
"""

from __future__ import annotations

from typing import Optional

from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

# Load environment variables from .env if present (does not override existing
# environment variables by default).
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def get_database_url(
    *,
    host: Optional[str] = None,
    port: Optional[str] = None,
    database: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None,
) -> str:
    """Build a PostgreSQL SQLAlchemy URL from environment variables.

    Environment variables:
        POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER,
        POSTGRES_PASSWORD

    Parameters are optional overrides; values are taken from the environment
    when not supplied. Passwords are never logged.
    """
    import os

    host = host or os.getenv("POSTGRES_HOST", "localhost")
    port = port or os.getenv("POSTGRES_PORT", "5432")
    database = database or os.getenv("POSTGRES_DB", "ops_pilot")
    user = user or os.getenv("POSTGRES_USER", "ops_pilot")
    password = password or os.getenv("POSTGRES_PASSWORD", "")

    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{database}"


_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None


def get_engine() -> Engine:
    """Return a singleton SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_engine(get_database_url(), pool_pre_ping=True)
    return _engine


def get_session_factory() -> sessionmaker:
    """Return a sessionmaker bound to the engine."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _session_factory


def get_session() -> Session:
    """Open a new database session."""
    return get_session_factory()()


def init_db() -> None:
    """Create all tables defined in the models."""
    from .models import Base  # imported here to avoid circularity

    Base.metadata.create_all(get_engine())
