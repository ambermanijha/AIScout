from datetime import datetime, timezone

import httpx

from app.adapters.arxiv import ArxivAdapter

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
