from app.config import settings
from app.db import sqlite as db
from app.llm.client import chat_json
from app.schemas import Event

SYSTEM = (
    "You summarize a cluster of AI-research news items that all describe the SAME "
    "underlying event. Produce ONE faithful, concise summary grounded ONLY in the "
    "provided sources. Do not add facts not present. Return JSON only."
)

SCHEMA_HINT = (
    'Return JSON: {"title": "<=12 words", "summary": "3-5 sentences", '
    '"topics": ["lowercase tags"]}'
)


def run_summarizer(events: list[Event]) -> list[Event]:
    for event in events:
        items = [db.get_item(iid) for iid in event.item_ids]
        items = [it for it in items if it is not None]
        if not items:
            continue
        sources_text = "\n\n".join(
            f"{i + 1}. {it.title}\n{it.body}" for i, it in enumerate(items)
        )
        user = f"SOURCES:\n{sources_text}"
        try:
            result = chat_json(SYSTEM, user, settings.SUMMARY_MODEL, SCHEMA_HINT)
            event.title = result.get("title") or event.title
            event.summary = result.get("summary", "")
            event.topics = result.get("topics", []) or []
            event.summary_model = settings.SUMMARY_MODEL
        except Exception as e:
            print(f"[summarizer] failed for event {event.id}: {e}")
            event.summary = event.summary or items[0].body[:400]
            event.summary_model = settings.SUMMARY_MODEL
        db.insert_event(event)
    return events
