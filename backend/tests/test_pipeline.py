import uuid
from datetime import datetime, timezone

import app.agents.critic as critic_mod
import app.agents.extractor as extractor_mod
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


def fake_extractor_chat_json(system, user, model, schema_hint=""):
    return {"nodes": [], "edges": []}


_NODE_NAME_VECTORS = {
    "gpt-5": [1.0, 0.0, 0.0, 0.0],
    "modelx": [1.0, 0.0, 0.0, 0.0],
    "benchy": [0.0, 1.0, 0.0, 0.0],
}


def fake_node_embed(texts):
    return [_NODE_NAME_VECTORS.get(t.lower(), [0.0, 0.0, 1.0, 0.0]) for t in texts]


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
    monkeypatch.setattr(extractor_mod, "chat_json", fake_extractor_chat_json)
    monkeypatch.setattr(extractor_mod, "embed", fake_node_embed)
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
        assert ev.interest_score == 1.0  # no profile keyword in the test summary -> default weight
        assert ev.interest_reason == "general AI research"

    eval_rows = db.get_eval_metrics()
    assert len([r for r in eval_rows if r["metric"] == "faithfulness"]) == len(events)
    assert len([r for r in eval_rows if r["metric"] == "interest_score"]) == len(events)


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


def _make_event(summary="Event summary", topics=None):
    from app.schemas import Event
    event = Event(
        id=str(uuid.uuid4()), title="Event", summary=summary, summary_model="test-model",
        topics=topics or [], item_ids=[], created_at=datetime.now(timezone.utc),
    )
    db.insert_event(event)
    return event


def test_extractor_entity_linking_collapses_alias_via_case_insensitive_match(monkeypatch):
    from app.agents.extractor import run_extractor

    monkeypatch.setattr(extractor_mod, "embed", fake_node_embed)

    calls = {"n": 0}

    def fake_chat_json(system, user, model, schema_hint=""):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"nodes": [{"type": "model", "name": "GPT-5"}], "edges": []}
        return {"nodes": [{"type": "model", "name": "gpt-5"}], "edges": []}

    monkeypatch.setattr(extractor_mod, "chat_json", fake_chat_json)

    event_a = _make_event(summary="GPT-5 released.")
    event_b = _make_event(summary="gpt-5 follow-up coverage.")

    run_extractor([event_a, event_b])

    nodes = db.get_all_nodes()
    assert len(nodes) == 1  # "GPT-5" and "gpt-5" collapsed into a single canonical node


def test_extractor_entity_linking_collapses_alias_via_embedding_similarity(monkeypatch):
    from app.agents.extractor import run_extractor

    def similarity_embed(texts):
        out = []
        for t in texts:
            if "gpt5" in t.lower().replace("-", "").replace(" ", ""):
                out.append([1.0, 0.0, 0.0, 0.0])
            else:
                out.append([0.0, 1.0, 0.0, 0.0])
        return out

    monkeypatch.setattr(extractor_mod, "embed", similarity_embed)

    calls = {"n": 0}

    def fake_chat_json(system, user, model, schema_hint=""):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"nodes": [{"type": "model", "name": "GPT-5"}], "edges": []}
        return {"nodes": [{"type": "model", "name": "GPT 5 (community nickname)"}], "edges": []}

    monkeypatch.setattr(extractor_mod, "chat_json", fake_chat_json)

    event_a = _make_event(summary="GPT-5 released.")
    event_b = _make_event(summary="GPT 5 (community nickname) follow-up.")

    run_extractor([event_a, event_b])

    nodes = db.get_all_nodes()
    assert len(nodes) == 1  # distinct surface names, near-identical embeddings -> one node


def test_extractor_creates_edges_with_event_provenance(monkeypatch):
    from app.agents.extractor import run_extractor

    monkeypatch.setattr(extractor_mod, "embed", fake_node_embed)

    def fake_chat_json(system, user, model, schema_hint=""):
        return {
            "nodes": [{"type": "model", "name": "ModelX"}, {"type": "benchmark", "name": "BenchY"}],
            "edges": [{"src": "ModelX", "dst": "BenchY", "relation": "beats_on"}],
        }

    monkeypatch.setattr(extractor_mod, "chat_json", fake_chat_json)

    event = _make_event(summary="ModelX beats BenchY.")
    run_extractor([event])

    nodes = {n.name: n for n in db.get_all_nodes()}
    assert {"ModelX", "BenchY"} <= set(nodes)

    rows = db.query_graph("beats_baseline")
    assert any(r["model"] == "ModelX" and r["benchmark"] == "BenchY" for r in rows)


def test_ranker_scores_events_by_interest_profile():
    from app.agents.ranker import run_ranker

    matching = _make_event(summary="A new ASR model for speech translation.", topics=["asr"])
    generic = _make_event(summary="A totally unrelated paper about gardening.")

    run_ranker([matching, generic])

    stored_match = db.get_event(matching.id)
    stored_generic = db.get_event(generic.id)

    assert stored_match.interest_score > stored_generic.interest_score
    assert "asr" in stored_match.interest_reason or "speech translation" in stored_match.interest_reason
    assert stored_generic.interest_reason == "general AI research"

    eval_rows = db.get_eval_metrics()
    interest_rows = [r for r in eval_rows if r["metric"] == "interest_score"]
    assert len(interest_rows) == 2
