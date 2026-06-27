import uuid
from datetime import datetime, timezone

import app.qa.agentic_rag as qa_mod
from app.db import sqlite as db
from app.db import vectors
from app.schemas import Event, Item


def make_event_with_item(title, summary, topics=None, vector=None):
    item = Item(
        id=str(uuid.uuid4()), source="arxiv", title=title, body=summary,
        url=f"http://example.com/{uuid.uuid4()}", published_at=datetime.now(timezone.utc),
    )
    db.upsert_item(item)
    if vector is not None:
        vectors.ensure_collection(vector_size=len(vector))
        vectors.upsert_vectors([item.id], [vector], [{"source": item.source, "published_at": item.published_at.isoformat()}])

    event = Event(
        id=str(uuid.uuid4()), title=title, summary=summary, summary_model="test-model",
        topics=topics or [], item_ids=[item.id], created_at=datetime.now(timezone.utc),
    )
    db.insert_event(event)
    return event


def test_planner_produces_valid_retrieval_plan(monkeypatch):
    def fake_chat_json(system, user, model, schema_hint=""):
        return {"date_range": None, "topics": ["rag"], "entities": ["GPT-5"], "semantic_query": "GPT-5 RAG performance"}

    monkeypatch.setattr(qa_mod, "chat_json", fake_chat_json)

    plan = qa_mod._plan("How does GPT-5 perform on RAG benchmarks?", [])
    assert plan.topics == ["rag"]
    assert plan.entities == ["GPT-5"]
    assert plan.semantic_query == "GPT-5 RAG performance"
    assert plan.date_range is None


def test_planner_falls_back_to_semantic_query_on_failure(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("llm down")

    monkeypatch.setattr(qa_mod, "chat_json", boom)

    plan = qa_mod._plan("What's new in speech translation?", [])
    assert plan.semantic_query == "What's new in speech translation?"
    assert plan.topics == []


def test_answer_says_no_info_when_store_is_empty():
    response = qa_mod._answer("Anything about quantum computing?", [])
    assert "don't have" in response.answer.lower()
    assert response.cited_event_ids == []


def test_answer_cites_only_retrieved_events(monkeypatch):
    event = make_event_with_item("RAG survey paper", "A survey of retrieval-augmented generation methods.")
    other_event_id = str(uuid.uuid4())

    def fake_chat(system, user, model):
        return f"RAG combines retrieval with generation [{event.id}]. Unrelated cite [{other_event_id}] should be dropped."

    monkeypatch.setattr(qa_mod, "chat", fake_chat)

    response = qa_mod._answer("What is RAG?", [event])
    assert response.cited_event_ids == [event.id]
    assert other_event_id not in response.cited_event_ids


def test_answer_question_end_to_end_grounded(monkeypatch):
    event = make_event_with_item(
        "New Speech Translation Benchmark", "Researchers release a new speech translation benchmark.",
        topics=["speech translation"], vector=[1.0, 0.0, 0.0, 0.0],
    )

    def fake_chat_json(system, user, model, schema_hint=""):
        return {"date_range": None, "topics": [], "entities": [], "semantic_query": "speech translation benchmark"}

    def fake_embed(texts):
        return [[1.0, 0.0, 0.0, 0.0] for _ in texts]

    def fake_chat(system, user, model):
        return f"A new speech translation benchmark was released [{event.id}]."

    monkeypatch.setattr(qa_mod, "chat_json", fake_chat_json)
    monkeypatch.setattr(qa_mod, "embed", fake_embed)
    monkeypatch.setattr(qa_mod, "chat", fake_chat)

    response = qa_mod.answer_question("What's new in speech translation?", [])
    assert response.cited_event_ids == [event.id]
    assert "speech translation" in response.answer.lower()


def test_answer_question_uses_history_for_followup(monkeypatch):
    captured_user_prompts = []

    def fake_chat_json(system, user, model, schema_hint=""):
        captured_user_prompts.append(user)
        return {"date_range": None, "topics": [], "entities": [], "semantic_query": "it"}

    monkeypatch.setattr(qa_mod, "chat_json", fake_chat_json)
    monkeypatch.setattr(qa_mod, "embed", lambda texts: [[0.0, 0.0, 0.0, 0.0] for _ in texts])
    monkeypatch.setattr(qa_mod, "chat", lambda *a, **k: "I don't have that information in my event store yet.")

    history = [{"role": "user", "content": "Tell me about GPT-5"}, {"role": "assistant", "content": "GPT-5 is a model."}]
    qa_mod.answer_question("What about its RAG performance?", history)

    assert "Tell me about GPT-5" in captured_user_prompts[0]
