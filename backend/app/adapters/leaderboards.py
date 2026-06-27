import json
import uuid
from datetime import datetime, timezone

import httpx

from app.adapters.base import SourceAdapter
from app.db import sqlite as db
from app.schemas import Item

LEADERBOARD_NAME = "HF eval-results trending"
TOP_N = 20
RUN_STATE_KEY = "leaderboard_snapshot:hf_eval_results"
API_URL = "https://huggingface.co/api/models"


class LeaderboardAdapter(SourceAdapter):
    name = "leaderboard"

    def fetch(self, since: datetime | None) -> list[Item]:
        try:
            return self._fetch(since)
        except Exception as e:
            print(f"[leaderboard] failed, returning no items: {e}")
            return []

    def _fetch(self, since: datetime | None) -> list[Item]:
        resp = httpx.get(
            API_URL,
            params={"filter": "eval-results", "sort": "trendingScore", "direction": -1, "limit": TOP_N},
            timeout=30,
        )
        resp.raise_for_status()
        current_top = [m["id"] for m in resp.json() if "id" in m]

        prev_raw = db.get_run_state(RUN_STATE_KEY)
        previous_top = set(json.loads(prev_raw)) if prev_raw else None
        db.set_run_state(RUN_STATE_KEY, json.dumps(current_top))

        if previous_top is None:
            return []

        now = datetime.now(timezone.utc)
        items = []
        for rank, model_id in enumerate(current_top, start=1):
            if model_id in previous_top:
                continue
            items.append(
                Item(
                    id=str(uuid.uuid4()),
                    source="leaderboard",
                    title=f"{model_id} entered top {TOP_N} on {LEADERBOARD_NAME}",
                    body=f"{model_id} is now ranked #{rank} on the {LEADERBOARD_NAME} leaderboard.",
                    url=f"https://huggingface.co/{model_id}#leaderboard-{LEADERBOARD_NAME.replace(' ', '-')}",
                    published_at=now,
                    raw_meta={"rank": rank, "leaderboard": LEADERBOARD_NAME},
                )
            )
        return items
