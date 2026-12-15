"""Azure Cosmos DB for NoSQL as the durable store of HomeChef (write-through).

How it works:
- Cosmos DB is the system of record. Every row of every table is one Cosmos document:
  {"id": "<table>-<row id>", "type": "<table>", "household_id": "<household id or 'shared'>", "data": {...}}.
  The container's partition key is /household_id.
- The app keeps a local working copy (a SQLite file recreated at every start) for its queries.
  At startup every document is loaded from Cosmos DB into the working copy.
- Every commit first writes its changes to Cosmos DB (inside the commit). If Cosmos DB refuses,
  the commit is cancelled, so the working copy never holds data that Cosmos DB does not have.
- The working copy belongs to one process: run at most ONE replica (max = 1) in this mode. Scaling to
  zero is fine, because every start reloads the working copy from Cosmos DB.
- Bookkeeping documents (type "meta", e.g. the AI spend total) are not tables; demo reset keeps them.

Without COSMOS_ENDPOINT the app uses its local SQLite file only (local development, tests).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, TypeDecorator, event
from sqlalchemy.orm import Session as SASession
from sqlmodel import Session, SQLModel

log = logging.getLogger("homechef.cosmos")

SHARED_PARTITION = "shared"
META_TYPE = "meta"  # app bookkeeping (e.g. the AI spend total): not a table, kept by demo reset
_container: Any | None = None
_hooks_installed = False


class StoreWriteError(RuntimeError):
    """Cosmos DB did not accept a write; the commit was cancelled."""


def connect(endpoint: str, key: str, database: str, container: str) -> Any:
    """Open (and create if missing) the database and the container (partition key /household_id)."""
    from azure.cosmos import CosmosClient, PartitionKey

    client = CosmosClient(endpoint, credential=key)
    db = client.create_database_if_not_exists(id=database)
    return db.create_container_if_not_exists(id=container, partition_key=PartitionKey(path="/household_id"))


def enable(container: Any) -> None:
    global _container
    _install_hooks()
    _container = container


def disable() -> None:
    global _container
    _container = None


def enabled() -> bool:
    return _container is not None


# --- documents -------------------------------------------------------------------------------

def _table_models() -> dict[str, type[SQLModel]]:
    from . import models

    found: dict[str, type[SQLModel]] = {}
    for value in vars(models).values():
        if isinstance(value, type) and issubclass(value, SQLModel) and hasattr(value, "__table__"):
            found[value.__table__.name] = value
    return found


def _plain(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def to_doc(obj: SQLModel) -> dict[str, Any]:
    table = obj.__table__  # type: ignore[attr-defined]
    data = {col.name: _plain(getattr(obj, col.name)) for col in table.columns}
    if table.name == "household":
        partition = data["id"]
    else:
        partition = data.get("household_id")
    return {
        "id": f"{table.name}-{data['id']}",
        "type": table.name,
        "household_id": str(partition) if partition is not None else SHARED_PARTITION,
        "data": data,
    }


def from_doc(model: type[SQLModel], data: dict[str, Any]) -> SQLModel:
    values: dict[str, Any] = {}
    for col in model.__table__.columns:  # type: ignore[attr-defined]
        if col.name not in data:
            continue
        value = data[col.name]
        col_type = col.type.impl if isinstance(col.type, TypeDecorator) else col.type  # e.g. UTC datetime types
        if isinstance(value, str) and isinstance(col_type, DateTime):
            value = datetime.fromisoformat(value)
        elif isinstance(value, str) and isinstance(col_type, Date):
            value = date.fromisoformat(value)
        values[col.name] = value
    return model(**values)


# --- write-through hooks -------------------------------------------------------------------------

def _install_hooks() -> None:
    global _hooks_installed
    if _hooks_installed:
        return
    _hooks_installed = True

    @event.listens_for(SASession, "after_flush")
    def _collect(session: SASession, _flush_context: Any) -> None:
        if _container is None or session.info.get("cosmos_skip"):
            return
        pending: dict[str, tuple[str, dict[str, Any]]] = session.info.setdefault("cosmos_pending", {})
        for obj in list(session.new) + list(session.dirty):
            if isinstance(obj, SQLModel) and hasattr(obj, "__table__"):
                doc = to_doc(obj)
                pending[doc["id"]] = ("upsert", doc)
        for obj in list(session.deleted):
            if isinstance(obj, SQLModel) and hasattr(obj, "__table__"):
                doc = to_doc(obj)
                pending[doc["id"]] = ("delete", doc)

    @event.listens_for(SASession, "before_commit")
    def _write(session: SASession) -> None:
        if _container is None or session.info.get("cosmos_skip"):
            return
        session.flush()
        pending = session.info.pop("cosmos_pending", {})
        if pending:
            apply(pending.values())

    @event.listens_for(SASession, "after_rollback")
    def _discard(session: SASession) -> None:
        session.info.pop("cosmos_pending", None)


def apply(ops: Iterable[tuple[str, dict[str, Any]]]) -> None:
    """Write upserts and deletes to Cosmos DB; raise StoreWriteError if any fails."""
    from azure.cosmos.exceptions import CosmosResourceNotFoundError

    container = _container
    if container is None:
        return

    def one(op: tuple[str, dict[str, Any]]) -> None:
        kind, doc = op
        if kind == "upsert":
            container.upsert_item(doc)
            return
        try:
            container.delete_item(item=doc["id"], partition_key=doc["household_id"])
        except CosmosResourceNotFoundError:
            pass

    ops = list(ops)
    try:
        if len(ops) <= 4:
            for op in ops:
                one(op)
        else:
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(one, ops))
    except Exception as exc:  # noqa: BLE001 - any SDK or network error cancels the commit
        log.error("Cosmos DB write failed (%s): %s", type(exc).__name__, exc)
        raise StoreWriteError(type(exc).__name__) from exc


# --- load and clear ----------------------------------------------------------------------------

def load_into(session: Session) -> int:
    """Copy every document from Cosmos DB into the (empty) working copy. Returns the document count."""
    if _container is None:
        return 0
    docs = list(_container.query_items(query="SELECT * FROM c", enable_cross_partition_query=True))
    models = _table_models()
    by_table: dict[str, list[dict[str, Any]]] = {}
    for doc in docs:
        if doc.get("type") == META_TYPE:
            continue
        if doc.get("type") in models and isinstance(doc.get("data"), dict):
            by_table.setdefault(doc["type"], []).append(doc["data"])
        else:
            log.warning("ignoring unknown Cosmos document %s", doc.get("id"))
    session.info["cosmos_skip"] = True
    try:
        for table in SQLModel.metadata.sorted_tables:  # parents before children
            for data in sorted(by_table.get(table.name, []), key=lambda d: d.get("id") or 0):
                session.add(from_doc(models[table.name], data))
            session.flush()
        session.commit()
    finally:
        session.info.pop("cosmos_skip", None)
    return len(docs)


def clear() -> int:
    """Delete every data document (demo reset); bookkeeping documents stay. Returns the number deleted."""
    if _container is None:
        return 0
    docs = [d for d in _container.query_items(query="SELECT c.id, c.household_id, c.type FROM c",
                                              enable_cross_partition_query=True)
            if d.get("type") != META_TYPE]
    apply(("delete", {"id": d["id"], "household_id": d["household_id"]}) for d in docs)
    return len(docs)


# --- bookkeeping documents ---------------------------------------------------------------------

def read_meta(name: str) -> dict[str, Any] | None:
    """Read a bookkeeping document's data, or None if it does not exist yet."""
    from azure.cosmos.exceptions import CosmosResourceNotFoundError

    if _container is None:
        return None
    try:
        doc = _container.read_item(item=f"{META_TYPE}-{name}", partition_key=SHARED_PARTITION)
    except CosmosResourceNotFoundError:
        return None
    data = doc.get("data")
    return data if isinstance(data, dict) else None


def write_meta(name: str, data: dict[str, Any]) -> None:
    if _container is None:
        return
    _container.upsert_item({"id": f"{META_TYPE}-{name}", "type": META_TYPE,
                            "household_id": SHARED_PARTITION, "data": data})
