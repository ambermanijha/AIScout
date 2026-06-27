import uuid
from datetime import datetime, timezone

from huggingface_hub import HfApi

from app.adapters.base import SourceAdapter
from app.config import settings
from app.schemas import Item


class HuggingFaceAdapter(SourceAdapter):
    name = "huggingface"

    def fetch(self, since: datetime | None) -> list[Item]:
        api = HfApi()
        per_query = max(1, settings.HF_MAX_RESULTS // 4)
        items: dict[str, Item] = {}

        for kind, sort in (("model", "createdAt"), ("model", "trendingScore"),
                           ("dataset", "createdAt"), ("dataset", "trendingScore")):
            try:
                items.update(self._fetch_one(api, kind, sort, per_query, since))
            except Exception as e:
                print(f"[huggingface] {kind}/{sort} failed: {e}")

        return list(items.values())[: settings.HF_MAX_RESULTS]

    def _fetch_one(self, api: HfApi, kind: str, sort: str, limit: int,
                    since: datetime | None) -> dict[str, Item]:
        if kind == "model":
            infos = api.list_models(sort=sort, direction=-1, limit=limit)
        else:
            infos = api.list_datasets(sort=sort, direction=-1, limit=limit)

        out: dict[str, Item] = {}
        for info in infos:
            repo_id = info.id
            created_at = getattr(info, "created_at", None) or datetime.now(timezone.utc)
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            if since is not None and created_at <= since:
                continue
            tags = getattr(info, "tags", None) or []
            url = f"https://huggingface.co/{'datasets/' if kind == 'dataset' else ''}{repo_id}"
            out[url] = Item(
                id=str(uuid.uuid4()),
                source="huggingface",
                title=f"{kind.capitalize()} released: {repo_id}",
                body=f"{kind.capitalize()} '{repo_id}' on HuggingFace Hub. Tags: {', '.join(tags[:10])}.",
                url=url,
                published_at=created_at,
                raw_meta={"kind": kind, "tags": tags, "sort": sort,
                          "downloads": getattr(info, "downloads", None),
                          "likes": getattr(info, "likes", None)},
            )
        return out
