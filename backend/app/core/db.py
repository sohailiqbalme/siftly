"""Database engine, declarative Base, and FastAPI session dependency."""

from collections.abc import Generator

from sqlalchemy import Engine, Table, create_engine, text
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# Single-worker uvicorn shape (infra/Dockerfile.backend runs one worker, no
# --workers flag): a small fixed pool is enough and bounds concurrent DB use.
DB_POOL_SIZE = 5
DB_MAX_OVERFLOW = 10
DB_POOL_TIMEOUT_SECONDS = 30


def session_dialect_name(db: Session) -> str:
    """Return the SQL dialect name (e.g. 'postgresql', 'sqlite') for a session."""
    bind = db.get_bind()
    return bind.dialect.name if bind is not None else "sqlite"


def dialect_insert(table: Table, dialect_name: str) -> postgresql.Insert | sqlite.Insert:
    """Return the dialect-specific INSERT construct for `table`.

    ON CONFLICT support lives on the PostgreSQL and SQLite Insert subclasses,
    not on the generic Insert, so callers build inserts through here with the
    session's dialect name and the same code runs on Postgres and SQLite.
    """
    if dialect_name == "postgresql":
        return postgresql.insert(table)
    return sqlite.insert(table)


def allow_immutable_mutation(db: Session) -> None:
    """Allow immutable-table UPDATE/DELETE for this transaction only.

    Postgres immutability triggers (migration 0013) block in-place edits
    of evidence-bearing rows. Legitimate paths — account deletion
    (assistant-history cascade), pruning legacy empty 8-K rows,
    migration/recovery — call this first; ``SET LOCAL`` scopes the
    bypass to the current transaction and it can never leak to another
    request. No-op on SQLite, where ORM guards cover application writes.
    """
    if session_dialect_name(db) == "postgresql":
        db.execute(text("SET LOCAL aidss.immutable_bypass = 'on'"))


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for module-owned ORM tables."""


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with pre-ping and explicit pooling enabled."""
    url = database_url if database_url is not None else settings.database_url
    if url.startswith("sqlite"):
        # SQLite uses its own pooling; QueuePool-only options are rejected there.
        return create_engine(url, pool_pre_ping=True)
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=DB_POOL_SIZE,
        max_overflow=DB_MAX_OVERFLOW,
        pool_timeout=DB_POOL_TIMEOUT_SECONDS,
    )


engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield one database session per request and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
