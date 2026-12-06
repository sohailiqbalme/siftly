"""Database engine, declarative Base, and FastAPI session dependency."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for module-owned ORM tables."""


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with pre-ping enabled."""
    url = database_url if database_url is not None else settings.database_url
    return create_engine(url, pool_pre_ping=True)


engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield one database session per request and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
