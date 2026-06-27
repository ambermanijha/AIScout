import json
import uuid
from pathlib import Path

from app.config import settings
from app.db import sqlite as db
from app.schemas import Event

_profile_cache: dict[str, float] | None = None


def _load_profile() -> dict[str, float]:
    global _profile_cache
    if _profile_cache is None:
        _profile_cache = json.loads(Path(settings.interest_profile_full_path).read_text())
    return _profile_cache


def run_ranker(events: list[Event]) -> list[Event]:
    # v2: replace with learned ranker over click logs
    profile = _load_profile()
    default_weight = profile.get("_default", 1.0)

    for event in events:
        haystack = " ".join([event.title, event.summary, *event.topics]).lower()
        matched = [kw for kw in profile if kw != "_default" and kw in haystack]

        if matched:
            event.interest_score = sum(profile[kw] for kw in matched)
            event.interest_reason = ", ".join(matched)
        else:
            event.interest_score = default_weight
            event.interest_reason = "general AI research"

        db.insert_event(event)
        db.log_eval(str(uuid.uuid4()), event.id, "interest_score", event.interest_score)
    return events
