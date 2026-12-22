"""SQLAlchemy engine, session factory, Postgres/SQLite configuration, and safe schema checks."""

from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _normalize_database_url(url: str) -> str:
    u = (url or "").strip()
    if u.startswith("postgres://"):
        u = "postgresql+psycopg2://" + u[len("postgres://") :]
    elif u.startswith("postgresql://"):
        u = "postgresql+psycopg2://" + u[len("postgresql://") :]
    return u


def _build_engine(database_url: str | None = None):
    settings = get_settings()
    url = _normalize_database_url(database_url or settings.database_url)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False}, future=True)
    # Use NullPool on serverless so ephemeral lambdas never exhaust Neon connection limits
    from app.config import IS_SERVERLESS

    if IS_SERVERLESS:
        return create_engine(url, poolclass=NullPool, future=True)
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10, future=True)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
_INITIALIZED_ENGINE_KEYS: set[tuple[int, str]] = set()


def _ensure_backward_compatible_columns(target_engine) -> None:
    """Non-destructively add new security/ownership columns to existing dev SQLite tables."""
    insp = inspect(target_engine)
    tables = set(insp.get_table_names())
    bool_default = "1" if target_engine.dialect.name == "sqlite" else "TRUE"
    add_columns = [
        ("conversations", "owner_id", "VARCHAR(128) DEFAULT 'default'"),
        ("policy_documents", "owner_id", "VARCHAR(128) DEFAULT 'default'"),
        ("saved_plans", "owner_id", "VARCHAR(128) DEFAULT 'default'"),
        ("saved_comparisons", "owner_id", "VARCHAR(128) DEFAULT 'default'"),
        ("recommendation_feedback", "owner_id", "VARCHAR(128) DEFAULT 'default'"),
        ("tracked_policies", "owner_id", "VARCHAR(128) DEFAULT 'default'"),
        ("user_profiles", "ai_consent_accepted", f"BOOLEAN DEFAULT {bool_default}"),
        ("user_profiles", "ai_consent_at", "VARCHAR(40) DEFAULT ''"),
    ]
    with target_engine.begin() as conn:
        for tbl, col, ddl in add_columns:
            if tbl in tables:
                existing_cols = {c["name"] for c in insp.get_columns(tbl)}
                if col not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN {col} {ddl}"))


def init_db(target_engine=None) -> None:
    """Create all database tables if they do not exist and ensure new columns exist."""
    from app.models import entities  # noqa: F401

    eng = target_engine or engine
    eng_key = (id(eng), str(eng.url))
    if eng_key in _INITIALIZED_ENGINE_KEYS:
        return

    # Fast cold-start skip for remote Postgres when core tables already exist
    if not str(eng.url).startswith("sqlite"):
        try:
            with eng.connect() as conn:
                row = conn.execute(
                    text(
                        "SELECT to_regclass('public.insurance_plans'), "
                        "to_regclass('public.user_profiles'), "
                        "to_regclass('public.financial_terms'), "
                        "to_regclass('public.private_file_blobs')"
                    )
                ).first()
                if row and all(row):
                    _INITIALIZED_ENGINE_KEYS.add(eng_key)
                    return
        except Exception:
            pass

    Base.metadata.create_all(bind=eng)
    _ensure_backward_compatible_columns(eng)
    _INITIALIZED_ENGINE_KEYS.add(eng_key)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
