"""Database engine and sessions (SQLite through SQLModel)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from sqlalchemy import event, inspect
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

_engine: Engine | None = None


def _ensure_sqlite_dir(url: str) -> None:
    prefix = "sqlite:///"
    if url.startswith(prefix) and ":memory:" not in url:
        path = Path(url[len(prefix):])
        path.parent.mkdir(parents=True, exist_ok=True)


def init_engine(url: str) -> Engine:
    global _engine
    if _engine is not None:
        _engine.dispose()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    _ensure_sqlite_dir(url)
    engine = create_engine(url, connect_args=connect_args)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver hook
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

    _engine = engine
    return engine


def get_engine() -> Engine:
    if _engine is None:
        from .config import get_settings

        return init_engine(get_settings().database_url)
    return _engine


def create_tables() -> None:
    from . import models  # noqa: F401  (register tables)

    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    add_missing_columns(engine)


def _default_sql(column: Any) -> str:
    """A DEFAULT clause for a scalar Python default, so existing rows get the model's default value.

    A column with a server_default (such as a JSON list, '[]') uses that instead.
    """
    server = getattr(column.server_default, "arg", None)
    if isinstance(server, str):
        return " DEFAULT '" + server.replace("'", "''") + "'"
    default = column.default
    if default is None or not getattr(default, "is_scalar", False):
        return ""
    value = default.arg
    if isinstance(value, bool):
        return f" DEFAULT {int(value)}"
    if isinstance(value, (int, float)):
        return f" DEFAULT {value}"
    if isinstance(value, str):
        return " DEFAULT '" + value.replace("'", "''") + "'"
    return ""


def add_missing_columns(engine: Engine) -> list[str]:
    """Additive migration for features added later: new columns of existing tables are added in place.

    Only new columns are handled (no renames or type changes). A new column needs a scalar default or
    must accept NULL. Returns the columns added, as "table.column".
    """
    added: list[str] = []
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue
            existing = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                col_type = column.type.compile(dialect=engine.dialect)
                conn.exec_driver_sql(
                    f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {col_type}{_default_sql(column)}')
                added.append(f"{table.name}.{column.name}")
    return added


def drop_tables() -> None:
    from . import models  # noqa: F401

    SQLModel.metadata.drop_all(get_engine())


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
