import uuid
from datetime import datetime, timezone

from app.agents.clusterer import run_clusterer
from app.db import sqlite as db
from app.db import vectors
from app.schemas import Item


def make_item(title, vec, published_at=None):
    item = Item(
        id=str(uuid.uuid4()),
        source="arxiv",
        title=title,
        body="body text",
        url=f"http://example.com/{uuid.uuid4()}",
        published_at=published_at or datetime.now(timezone.utc),
    )
    db.upsert_item(item)
    return item, vec


def seed(items_and_vecs):
    vectors.ensure_collection(vector_size=len(items_and_vecs[0][1]))
    ids = [it.id for it, _ in items_and_vecs]
    vecs = [v for _, v in items_and_vecs]
    payloads = [{"source": it.source, "published_at": it.published_at.isoformat()} for it, _ in items_and_vecs]
    vectors.upsert_vectors(ids, vecs, payloads)
    return [it for it, _ in items_and_vecs]


def test_near_duplicates_cluster_together_and_distinct_item_separate():
    a, va = make_item("Paper A about X", [1.0, 0.0, 0.0, 0.0])
    b, vb = make_item("Paper B about X (duplicate coverage)", [0.99, 0.01, 0.0, 0.0])
    c, vc = make_item("Unrelated paper about Y", [0.0, 0.0, 0.0, 1.0])

    items = seed([(a, va), (b, vb), (c, vc)])
    touched = run_clusterer(items)

    all_events = db.get_events(limit=1000)
    assert len(all_events) == 2

    event_for = {}
    for ev in all_events:
        for iid in ev.item_ids:
            event_for[iid] = ev.id

    assert event_for[a.id] == event_for[b.id]
    assert event_for[c.id] != event_for[a.id]


def test_clusterer_is_idempotent_on_rerun():
    a, va = make_item("Paper A about X", [1.0, 0.0, 0.0, 0.0])
    b, vb = make_item("Paper B about X (duplicate coverage)", [0.99, 0.01, 0.0, 0.0])
    items = seed([(a, va), (b, vb)])

    run_clusterer(items)
    first_events = db.get_events(limit=1000)
    assert len(first_events) == 1

    run_clusterer([])
    second_events = db.get_events(limit=1000)
    assert len(second_events) == 1
    assert sorted(second_events[0].item_ids) == sorted(first_events[0].item_ids)
