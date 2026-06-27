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
    assert resp.json()["title"] == "Test Event"

    resp = client.get("/events/does-not-exist")
    assert resp.status_code == 404

    resp = client.post("/events/ev-1/seen")
    assert resp.status_code == 200

    resp = client.get("/briefing")
    assert resp.json() == []


def test_eval_metrics_returns_logged_data(client):
    db.log_eval(str(uuid.uuid4()), "ev-1", "faithfulness", 0.8)
    db.log_eval(str(uuid.uuid4()), "ev-2", "faithfulness", 0.4)

    resp = client.get("/eval/metrics")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    assert {r["value"] for r in body} == {0.8, 0.4}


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
