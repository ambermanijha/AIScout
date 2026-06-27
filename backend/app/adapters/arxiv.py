import time
import uuid
from datetime import datetime, timezone

import feedparser
import httpx

from app.adapters.base import SourceAdapter
from app.config import settings
from app.schemas import Item

CATEGORIES = ["cs.CL", "cs.LG", "cs.AI", "eess.AS"]
ARXIV_API = "https://export.arxiv.org/api/query"


class ArxivAdapter(SourceAdapter):
    name = "arxiv"

    def fetch(self, since: datetime | None) -> list[Item]:
        items: list[Item] = []
        for i, cat in enumerate(CATEGORIES):
            try:
                items.extend(self._fetch_category(cat, since))
            except Exception as e:
                print(f"[arxiv] category {cat} failed: {e}")
            if i < len(CATEGORIES) - 1:
                time.sleep(3)
        return items

    def _fetch_category(self, category: str, since: datetime | None) -> list[Item]:
        params = {
            "search_query": f"cat:{category}",
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": settings.ARXIV_MAX_RESULTS,
        }
        resp = httpx.get(ARXIV_API, params=params, timeout=30)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)

        items: list[Item] = []
        for entry in feed.entries:
            published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
            if since is not None and published <= since:
                continue
            authors = [a.get("name") for a in entry.get("authors", [])]
            items.append(
                Item(
                    id=str(uuid.uuid4()),
                    source="arxiv",
                    title=entry.title.replace("\n", " ").strip(),
                    body=entry.summary.replace("\n", " ").strip(),
                    url=entry.id,
                    published_at=published,
                    raw_meta={"authors": authors, "category": category},
                )
            )
        return items
