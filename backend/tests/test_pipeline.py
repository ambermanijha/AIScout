import uuid
from datetime import datetime, timezone

import app.agents.critic as critic_mod
import app.agents.fetcher as fetcher_mod
import app.agents.summarizer as summarizer_mod
import app.pipeline as pipeline_mod
from app.adapters.base import SourceAdapter
from app.db import sqlite as db
from app.schemas import Item

FAKE_DIM = 4


class FixtureAdapter(SourceAdapter):
    name = "fixture"

    def __init__(self, items):
        self._items = items

    def fetch(self, since):
        return self._items


class BrokenAdapter(SourceAdapter):
    name = "broken"

    def fetch(self, since):
        raise RuntimeError("source is down")


def fake_embed(texts):
    vecs = []
    for t in texts:
        if "speech translation" in t.lower():
            vecs.append([1.0, 0.0, 0.0, 0.0])
        else:
            vecs.append([0.0, 1.0, 0.0, 0.0])
    return vecs


def fake_chat_json(system, user, model, schema_hint=""):
    return {"title": "A faithful test summary", "summary": "Three sentences. Of summary. Here.", "topics": ["test"]}


def fake_critic_chat_json(system, user, model, schema_hint=""):
    return {"faithfulness_score": 0.91, "flags": []}


def make_fixture_items():
    return [
        Item(
            id=str(uuid.uuid4()), source="arxiv", title="New Speech Translation Model",
            body="We present a new speech translation model.",
            url=f"http://example.com/{uuid.uuid4()}", published_at=datetime.now(timezone.utc),
        ),
        Item(
            id=str(uuid.uuid4()), source="arxiv", title="Speech Translation Model, follow-up coverage",
            body="A follow-up article on the same speech translation model.",
            url=f"http://example.com/{uuid.uuid4()}", published_at=datetime.now(timezone.utc),
        ),
        Item(
            id=str(uuid.uuid4()), source="arxiv", title="Unrelated Vision Paper",
            body="A completely unrelated computer vision paper.",
            url=f"http://example.com/{uuid.uuid4()}", published_at=datetime.now(timezone.utc),
        ),
    ]


def run_stubbed_pipeline(monkeypatch, items, extra_adapters=None):
    adapters = [FixtureAdapter(items)] + (extra_adapters or [])
    monkeypatch.setattr(pipeline_mod, "get_adapters", lambda: adapters)
    monkeypatch.setattr(fetcher_mod, "embed", fake_embed)
    monkeypatch.setattr(fetcher_mod, "embedding_dim", lambda: FAKE_DIM)
    monkeypatch.setattr(summarizer_mod, "chat_json", fake_chat_json)
    monkeypatch.setattr(critic_mod, "chat_json", fake_critic_chat_json)
    return pipeline_mod.run_pipeline()


def test_pipeline_creates_clustered_summarized_events(monkeypatch):
    items = make_fixture_items()
    result = run_stubbed_pipeline(monkeypatch, items)

    assert result.items_ingested == 3
    assert "fixture" in result.sources_ok

    events = db.get_events(limit=1000)
    assert len(events) == 2  # two speech-translation items merge, vision paper stands alone

    for ev in events:
        assert ev.summary == "Three sentences. Of summary. Here."
        assert ev.summary_model != ""
        assert ev.faithfulness_score == 0.91
        assert ev.faithfulness_flags == []

    eval_rows = db.get_eval_metrics()
    assert len(eval_rows) == len(events)
    assert all(r["metric"] == "faithfulness" for r in eval_rows)


def test_pipeline_survives_one_broken_source(monkeypatch):
    items = make_fixture_items()
    result = run_stubbed_pipeline(monkeypatch, items, extra_adapters=[BrokenAdapter()])

    assert result.items_ingested == 3
    assert "fixture" in result.sources_ok
    assert "broken" in result.sources_failed
    events = db.get_events(limit=1000)
    assert len(events) == 2


def test_pipeline_rerun_creates_no_duplicates(monkeypatch):
    items = make_fixture_items()
    run_stubbed_pipeline(monkeypatch, items)
    first_count = len(db.get_events(limit=1000))
    first_item_count = len(db.get_recent_items(datetime(2000, 1, 1, tzinfo=timezone.utc)))

    # second run with the *same* items (same urls) must not duplicate anything
    result2 = run_stubbed_pipeline(monkeypatch, items)

    assert result2.items_ingested == 0
    second_count = len(db.get_events(limit=1000))
    second_item_count = len(db.get_recent_items(datetime(2000, 1, 1, tzinfo=timezone.utc)))
    assert second_count == first_count
    assert second_item_count == first_item_count


def test_critic_scores_event_and_logs_eval(monkeypatch):
    from app.agents.critic import run_critic
    from app.schemas import Event, Item

    item = Item(
        id=str(uuid.uuid4()), source="arxiv", title="Paper X", body="Paper X shows result Y.",
        url=f"http://example.com/{uuid.uuid4()}", published_at=datetime.now(timezone.utc),
    )
    db.upsert_item(item)
    event = Event(
        id=str(uuid.uuid4()), title="Event X", summary="Paper X shows result Y.",
        summary_model="test-model", item_ids=[item.id], created_at=datetime.now(timezone.utc),
    )
    db.insert_event(event)

    monkeypatch.setattr(critic_mod, "chat_json", fake_critic_chat_json)
    run_critic([event])

    stored = db.get_event(event.id)
    assert stored.faithfulness_score == 0.91
    eval_rows = db.get_eval_metrics()
    assert len(eval_rows) == 1
    assert eval_rows[0]["metric"] == "faithfulness"
    assert eval_rows[0]["value"] == 0.91
