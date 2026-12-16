"""SQLAlchemy 2.0 database engine (SQLite WAL default, PostgreSQL ready) and readiness probe helper."""

from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    """Declarative base for unified ClearOps Phase 7 ORM models."""


def _build_engine(db_url: str) -> Engine:
    is_sqlite = db_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    eng = create_engine(
        db_url,
        connect_args=connect_args,
        pool_pre_ping=not is_sqlite,
        future=True,
    )
    if is_sqlite:

        @event.listens_for(eng, "connect")
        def _configure_sqlite(dbapi_conn, _conn_record) -> None:  # type: ignore[no-untyped-def]
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.close()

    return eng


engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db_tables() -> None:
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def check_db_readiness() -> bool:
    try:
        with engine.connect() as conn:
            val = conn.execute(text("SELECT 1")).scalar()
            return val == 1
    except Exception:
        return False


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
