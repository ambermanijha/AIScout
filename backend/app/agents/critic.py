import uuid
from datetime import datetime, timezone

from app.config import settings
from app.db import sqlite as db
from app.llm.client import chat_json
from app.schemas import Event

SYSTEM = (
    "You are a strict fact-checker. Given a SUMMARY and its SOURCES, judge whether "
    "every claim in the summary is supported by the sources. Output a faithfulness "
    "score in [0,1] and list any unsupported/contradicted claims. Return JSON only."
)

SCHEMA_HINT = (
    'Return JSON: {"faithfulness_score": 0.0-1.0, "flags": ["unsupported claim ...", ...]}'
)


def run_critic(events: list[Event]) -> list[Event]:
    for event in events:
        items = [db.get_item(iid) for iid in event.item_ids]
        items = [it for it in items if it is not None]
        if not items or not event.summary:
            continue
        sources_text = "\n\n".join(
            f"{i + 1}. {it.title}\n{it.body}" for i, it in enumerate(items)
        )
        user = f"SOURCES:\n{sources_text}\n\nSUMMARY:\n{event.summary}"
        try:
            result = chat_json(SYSTEM, user, settings.CRITIC_MODEL, SCHEMA_HINT)
            score = float(result.get("faithfulness_score", 0.0))
            flags = result.get("flags", []) or []
        except Exception as e:
            print(f"[critic] failed for event {event.id}: {e}")
            score = 0.0
            flags = [f"critic error: {e}"]

        event.faithfulness_score = score
        event.faithfulness_flags = flags
        db.insert_event(event)
        db.log_eval(str(uuid.uuid4()), event.id, "faithfulness", score)
    return events
