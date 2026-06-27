import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx
from huggingface_hub import HfApi

from app.adapters.arxiv import ArxivAdapter
from app.adapters.huggingface import HuggingFaceAdapter
from app.adapters.leaderboards import LeaderboardAdapter
from app.db import sqlite as db

ATOM_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2501.00001v1</id>
    <title>A Great Paper About Speech Translation</title>
    <summary>This paper introduces a new speech translation model.</summary>
    <published>2026-06-01T00:00:00Z</published>
    <author><name>Jane Doe</name></author>
  </entry>
</feed>
"""


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


def test_arxiv_adapter_parses_items(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: FakeResponse(ATOM_FEED))
    monkeypatch.setattr("time.sleep", lambda *_a, **_k: None)

    adapter = ArxivAdapter()
    items = adapter.fetch(since=None)

    assert len(items) == 4  # one per category in CATEGORIES, same feed each time
    first = items[0]
    assert first.source == "arxiv"
    assert "Speech Translation" in first.title
    assert first.url == "http://arxiv.org/abs/2501.00001v1"


def test_arxiv_adapter_respects_since(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: FakeResponse(ATOM_FEED))
    monkeypatch.setattr("time.sleep", lambda *_a, **_k: None)

    adapter = ArxivAdapter()
    since = datetime(2026, 6, 2, tzinfo=timezone.utc)
    items = adapter.fetch(since=since)
    assert items == []


def test_arxiv_adapter_fails_soft(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr(httpx, "get", boom)
    monkeypatch.setattr("time.sleep", lambda *_a, **_k: None)

    adapter = ArxivAdapter()
    items = adapter.fetch(since=None)
    assert items == []


@dataclass
class FakeHubInfo:
    id: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    tags: list = field(default_factory=list)
    downloads: int = 0
    likes: int = 0


def test_huggingface_adapter_maps_models_and_datasets(monkeypatch):
    model_info = FakeHubInfo(id="org/new-model", tags=["text-generation"])
    dataset_info = FakeHubInfo(id="org/new-dataset", tags=["nlp"])

    monkeypatch.setattr(HfApi, "list_models", lambda self, **kw: [model_info])
    monkeypatch.setattr(HfApi, "list_datasets", lambda self, **kw: [dataset_info])

    adapter = HuggingFaceAdapter()
    items = adapter.fetch(since=None)

    sources = {it.source for it in items}
    assert sources == {"huggingface"}
    urls = {it.url for it in items}
    assert "https://huggingface.co/org/new-model" in urls
    assert "https://huggingface.co/datasets/org/new-dataset" in urls


def test_huggingface_adapter_fails_soft(monkeypatch):
    def boom(self, **kw):
        raise RuntimeError("hub down")

    monkeypatch.setattr(HfApi, "list_models", boom)
    monkeypatch.setattr(HfApi, "list_datasets", boom)

    adapter = HuggingFaceAdapter()
    items = adapter.fetch(since=None)
    assert items == []


def test_leaderboard_adapter_emits_only_new_entrants_after_first_snapshot(monkeypatch):
    class FakeResp:
        def __init__(self, ids):
            self._ids = ids

        def raise_for_status(self):
            pass

        def json(self):
            return [{"id": i} for i in self._ids]

    calls = {"n": 0}

    def fake_get(url, params=None, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return FakeResp(["org/a", "org/b"])
        return FakeResp(["org/a", "org/c"])

    monkeypatch.setattr(httpx, "get", fake_get)

    adapter = LeaderboardAdapter()
    first = adapter.fetch(since=None)
    assert first == []  # no baseline yet, no false "entrants"

    second = adapter.fetch(since=None)
    assert len(second) == 1
    assert "org/c" in second[0].title


def test_leaderboard_adapter_fails_soft(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("hf api down")

    monkeypatch.setattr(httpx, "get", boom)

    adapter = LeaderboardAdapter()
    items = adapter.fetch(since=None)
    assert items == []
