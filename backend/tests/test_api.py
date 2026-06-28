import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

import app.main as main_mod
from app.db import sqlite as db
from app.schemas import Event, Item, PipelineRunResult


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main_mod, "check_ollama_ready", lambda: None)
    monkeypatch.setattr(main_mod, "embedding_dim", lambda: 4)  # skip a redundant real model call; already warmed in conftest
    with TestClient(main_mod.app) as c:
        yield c


def test_briefing_empty_store(client):
    resp = client.get("/briefing")
    assert resp.status_code == 200
    assert resp.json() == []


def test_pipeline_run_endpoint_delegates_to_pipeline(client, monkeypatch):
    fake_result = PipelineRunResult(events_created=2, items_ingested=3, sources_ok=["fixture"], sources_failed=[])
    monkeypatch.setattr(main_mod, "run_pipeline", lambda: fake_result)

    resp = client.post("/pipeline/run")
    assert resp.status_code == 200
    body = resp.json()
    assert body["events_created"] == 2
    assert body["items_ingested"] == 3


def test_briefing_and_event_detail_and_seen(client):
    event = Event(
        id="ev-1", title="Test Event", summary="Test summary", summary_model="test-model",
        interest_score=1.0, interest_reason="test", topics=["test"], item_ids=["it-1"],
        created_at=datetime.now(timezone.utc),
    )
    db.insert_event(event)

    resp = client.get("/briefing")
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["id"] == "ev-1"

    resp = client.get("/events/ev-1")
    assert resp.status_code == 200
    body = resp.json()
    assert body["event"]["title"] == "Test Event"
    assert body["sources"] == []
    assert body["nodes"] == []

    resp = client.get("/events/does-not-exist")
    assert resp.status_code == 404

    resp = client.post("/events/ev-1/seen")
    assert resp.status_code == 200

    resp = client.get("/briefing")
    assert resp.json() == []


def test_briefing_includes_source_url_and_published_at(client):
    from app.schemas import Item

    published = datetime(2026, 6, 20, 9, 30, tzinfo=timezone.utc)
    item = Item(
        id="it-2", source="arxiv", title="Source Paper", body="body",
        url="https://arxiv.org/abs/9999.99999", published_at=published,
    )
    db.upsert_item(item)
    event = Event(
        id="ev-2", title="Event With Source", summary="summary", summary_model="test-model",
        item_ids=["it-2"], created_at=datetime.now(timezone.utc),
    )
    db.insert_event(event)

    resp = client.get("/briefing")
    assert resp.status_code == 200
    body = next(e for e in resp.json() if e["id"] == "ev-2")
    assert body["source_url"] == "https://arxiv.org/abs/9999.99999"
    assert body["published_at"].startswith("2026-06-20")

    resp = client.get("/events/ev-2")
    assert resp.json()["event"]["source_url"] == "https://arxiv.org/abs/9999.99999"


def test_eval_metrics_returns_logged_data(client):
    db.log_eval(str(uuid.uuid4()), "ev-1", "faithfulness", 0.8)
    db.log_eval(str(uuid.uuid4()), "ev-2", "faithfulness", 0.4)

    resp = client.get("/eval/metrics")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    assert {r["value"] for r in body} == {0.8, 0.4}


def test_chat_endpoint_says_no_info_on_empty_store(client):
    resp = client.post("/chat", json={"message": "What's new in speech translation?", "history": []})
    assert resp.status_code == 200
    body = resp.json()
    assert "don't have" in body["answer"].lower()
    assert body["cited_event_ids"] == []


def test_chat_endpoint_delegates_to_agentic_rag(client, monkeypatch):
    from app.schemas import ChatResponse

    fake_response = ChatResponse(answer="GPT-5 beats baseline [ev-1].", cited_event_ids=["ev-1"])
    monkeypatch.setattr(main_mod, "answer_question", lambda message, history: fake_response)

    resp = client.post("/chat", json={"message": "How does GPT-5 do?", "history": []})
    assert resp.status_code == 200
    body = resp.json()
    assert body["cited_event_ids"] == ["ev-1"]


def test_graph_query_endpoint(client):
    from app.schemas import Edge, Node

    now = datetime.now(timezone.utc)
    model = Node(id=str(uuid.uuid4()), type="model", name="ModelX", canonical_name="ModelX", first_seen=now)
    org = Node(id=str(uuid.uuid4()), type="org", name="OrgY", canonical_name="OrgY", first_seen=now)
    db.insert_node(model)
    db.insert_node(org)
    db.insert_edge(Edge(
        id=str(uuid.uuid4()), src_node_id=org.id, dst_node_id=model.id,
        relation="released_by", event_id="ev-x", created_at=now,
    ))

    resp = client.get("/graph/query", params={"type": "top_orgs"})
    assert resp.status_code == 200
    assert any(r["org"] == "OrgY" for r in resp.json())

    resp = client.get("/graph/query", params={"type": "new_models"})
    assert resp.status_code == 200
    assert any(r["name"] == "ModelX" for r in resp.json())

    resp = client.get("/graph/query", params={"type": "not_a_real_type"})
    assert resp.status_code == 400


def test_leaderboards_returns_leaderboard_source_items(client):
    item = Item(
        id=str(uuid.uuid4()), source="leaderboard", title="org/model entered top 20",
        body="...", url=f"http://example.com/{uuid.uuid4()}", published_at=datetime.now(timezone.utc),
    )
    db.upsert_item(item)

    resp = client.get("/leaderboards")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["source"] == "leaderboard"
