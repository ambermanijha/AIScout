import uuid
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.db import sqlite as db
from app.db import vectors
from app.schemas import Event, Item


def run_clusterer(new_items: list[Item]) -> list[Event]:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=48)
    recent_items = db.get_recent_items(cutoff)

    candidates: dict[str, Item] = {it.id: it for it in recent_items}
    for it in new_items:
        candidates[it.id] = it
    candidate_items = sorted(candidates.values(), key=lambda i: i.published_at, reverse=True)

    item_to_event: dict[str, Event] = {}
    for ev in db.get_events(limit=100000):
        for iid in ev.item_ids:
            item_to_event[iid] = ev

    touched: dict[str, Event] = {}

    for item in candidate_items:
        if item.id in item_to_event:
            continue
        vec = vectors.get_vector(item.id)
        if vec is None:
            continue

        neighbors = vectors.search(vec, top_k=10, since=cutoff)
        best_event: Event | None = None
        best_score = -1.0
        for n in neighbors:
            nid = n["item_id"]
            if nid == item.id or nid not in item_to_event:
                continue
            if n["score"] >= settings.CLUSTER_SIM_THRESHOLD and n["score"] > best_score:
                best_event = item_to_event[nid]
                best_score = n["score"]

        if best_event is not None:
            best_event.item_ids.append(item.id)
            item_to_event[item.id] = best_event
            touched[best_event.id] = best_event
        else:
            new_event = Event(
                id=str(uuid.uuid4()),
                title=item.title,
                summary="",
                summary_model="",
                topics=[],
                item_ids=[item.id],
                created_at=now,
            )
            item_to_event[item.id] = new_event
            touched[new_event.id] = new_event

    for ev in touched.values():
        db.insert_event(ev)

    return list(touched.values())
