from datetime import datetime, timezone

from app.adapters.base import SourceAdapter
from app.db import sqlite as db
from app.db import vectors
from app.llm.client import embed, embedding_dim
from app.schemas import Item


def run_fetcher(adapters: list[SourceAdapter]) -> tuple[list[Item], list[str], list[str]]:
    all_items: list[Item] = []
    sources_ok: list[str] = []
    sources_failed: list[str] = []

    for adapter in adapters:
        since = db.get_last_run_at(adapter.name)
        try:
            items = adapter.fetch(since)
            sources_ok.append(adapter.name)
        except Exception as e:
            print(f"[fetcher] adapter {adapter.name} raised unexpectedly: {e}")
            items = []
            sources_failed.append(adapter.name)
        all_items.extend(items)
        db.set_last_run_at(adapter.name, datetime.now(timezone.utc))

    new_items = [it for it in all_items if not db.item_exists_by_url(it.url)]

    seen_urls: set[str] = set()
    deduped: list[Item] = []
    for it in new_items:
        if it.url in seen_urls:
            continue
        seen_urls.add(it.url)
        deduped.append(it)

    if deduped:
        vectors.ensure_collection(embedding_dim())
        bodies = [f"{it.title}\n{it.body}" for it in deduped]
        vecs = embed(bodies)
        vectors.upsert_vectors(
            ids=[it.id for it in deduped],
            vectors=vecs,
            payloads=[{"source": it.source, "published_at": it.published_at.isoformat()} for it in deduped],
        )
        for it, v in zip(deduped, vecs):
            it.embedding_id = it.id
            db.upsert_item(it)

    return deduped, sources_ok, sources_failed
