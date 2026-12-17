"""Cosmos DB write-through store, tested against an in-memory stand-in for a Cosmos container."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from azure.cosmos.exceptions import CosmosResourceNotFoundError
from fastapi.testclient import TestClient

from homechef import cosmos_store
from homechef.main import create_app
from tests.conftest import ADMIN_KEY, TODAY, make_settings


class FakeContainer:
    """Same calls the store makes on azure.cosmos ContainerProxy: upsert_item, delete_item, query_items."""

    def __init__(self) -> None:
        self.items: dict[tuple[str, str], dict[str, Any]] = {}
        self.fail_writes = False

    def upsert_item(self, body: dict[str, Any]) -> dict[str, Any]:
        if self.fail_writes:
            raise RuntimeError("simulated Cosmos DB outage")
        self.items[(body["household_id"], body["id"])] = copy.deepcopy(body)
        return body

    def delete_item(self, item: str, partition_key: str) -> None:
        if self.fail_writes:
            raise RuntimeError("simulated Cosmos DB outage")
        if (partition_key, item) not in self.items:
            raise CosmosResourceNotFoundError(status_code=404, message="Not found")
        del self.items[(partition_key, item)]

    def read_item(self, item: str, partition_key: str) -> dict[str, Any]:
        if (partition_key, item) not in self.items:
            raise CosmosResourceNotFoundError(status_code=404, message="Not found")
        return copy.deepcopy(self.items[(partition_key, item)])

    def query_items(self, query: str, enable_cross_partition_query: bool | None = None) -> list[dict[str, Any]]:
        return [copy.deepcopy(v) for v in self.items.values()]

    def types(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for doc in self.items.values():
            out[doc["type"]] = out.get(doc["type"], 0) + 1
        return out


@pytest.fixture
def boot(tmp_path, monkeypatch):
    """boot(container) starts a fresh app process (new working copy) on the given container."""
    monkeypatch.setenv("HC_TODAY", TODAY)
    clients: list[TestClient] = []

    def _boot(container: FakeContainer) -> TestClient:
        n = len(clients)
        settings = make_settings(tmp_path, cosmos_cache_path=str(tmp_path / f"cache-{n}.db"))
        client = TestClient(create_app(settings, cosmos_container=container))
        client.__enter__()
        clients.append(client)
        return client

    yield _boot
    for c in clients:
        c.__exit__(None, None, None)
    cosmos_store.disable()


def test_first_boot_seeds_into_cosmos(boot):
    container = FakeContainer()
    client = boot(container)
    assert client.get("/api/health").json()["store"] == "cosmos"
    types = container.types()
    assert types["household"] == 1 and types["recipe"] >= 20 and types["inventory_item"] >= 20
    household = next(d for d in container.items.values() if d["type"] == "household")
    assert household["household_id"] == str(household["data"]["id"])
    recipe = next(d for d in container.items.values() if d["type"] == "recipe")
    assert recipe["household_id"] == cosmos_store.SHARED_PARTITION
    assert recipe["id"] == f"recipe-{recipe['data']['id']}"


def test_changes_survive_a_restart(boot):
    container = FakeContainer()
    first = boot(container)
    item = first.get("/api/inventory").json()[0]
    first.patch(f"/api/inventory/{item['id']}", json={"quantity": 123})
    msg = first.post("/api/chat", json={"conversation_id": None,
                                        "message": "Plan dinners for the next 3 days using what's expiring"}).json()
    card = next(c for c in msg["message"]["cards"] if c["kind"] == "meal_plan")
    assert first.post(f"/api/approvals/{card['id']}/approve").json()["status"] == "approved"
    plan_before = first.get("/api/meal-plan/current").json()
    docs_before = len(container.items)

    second = boot(container)  # a new process: empty working copy, loaded from Cosmos DB
    assert len(container.items) == docs_before  # loading writes nothing
    again = {i["id"]: i for i in second.get("/api/inventory").json()}
    assert again[item["id"]]["quantity"] == 123
    plan_after = second.get("/api/meal-plan/current").json()
    assert plan_after["id"] == plan_before["id"] and plan_after["meals"] == plan_before["meals"]
    card_after = next(c for c in second.get("/api/approvals").json() if c["id"] == card["id"])
    assert card_after["status"] == "approved"
    # New rows after a restart get new ids and are stored too.
    new = second.post("/api/inventory", json={"name": "lime", "quantity": 4, "unit": "pcs"}).json()
    assert any(d["id"] == f"inventory_item-{new['id']}" for d in container.items.values())


def test_delete_removes_the_document(boot):
    container = FakeContainer()
    client = boot(container)
    item = client.get("/api/inventory").json()[0]
    assert client.delete(f"/api/inventory/{item['id']}").status_code == 204
    assert not any(d["id"] == f"inventory_item-{item['id']}" for d in container.items.values())


def test_a_refused_write_cancels_the_change(boot):
    container = FakeContainer()
    client = boot(container)
    before = len(client.get("/api/inventory").json())
    container.fail_writes = True
    r = client.post("/api/inventory", json={"name": "kiwi", "quantity": 2, "unit": "pcs"})
    assert r.status_code == 503 and "database" in r.json()["detail"].lower()
    container.fail_writes = False
    names = [i["name"] for i in client.get("/api/inventory").json()]
    assert len(names) == before and "kiwi" not in names


def test_demo_reset_clears_and_reseeds_cosmos(boot):
    container = FakeContainer()
    client = boot(container)
    fresh = container.types()
    msg = client.post("/api/chat", json={"conversation_id": None,
                                         "message": "Plan dinners for the next 3 days using what's expiring"}).json()
    card = next(c for c in msg["message"]["cards"] if c["kind"] == "meal_plan")
    client.post(f"/api/approvals/{card['id']}/approve")
    assert container.types() != fresh
    assert client.post("/api/demo/reset", headers={"X-Admin-Key": ADMIN_KEY}).json() == {"ok": True}
    after = container.types()
    # Bookkeeping stays (the chat added the visitor allowance); the data is the fresh sample again.
    assert after.pop("meta") == fresh.pop("meta") + 1
    assert after == fresh


def test_ai_spend_total_survives_demo_reset_and_restart(boot):
    from types import SimpleNamespace

    from homechef.llm import client as llm_client

    container = FakeContainer()
    first = boot(container)
    llm_client.get_meter().record(SimpleNamespace(input_tokens=100_000, output_tokens=10_000), 2.0, 10.0)
    assert first.get("/api/health").json()["ai_spent_usd"] == 0.3
    assert container.types()[cosmos_store.META_TYPE] == 2  # the spend total and the demo's seeded day
    assert first.post("/api/demo/reset", headers={"X-Admin-Key": ADMIN_KEY}).json() == {"ok": True}
    assert container.types()[cosmos_store.META_TYPE] == 2  # demo reset keeps the spend total
    second = boot(container)  # a new process loads the saved total
    assert second.get("/api/health").json()["ai_spent_usd"] == 0.3
