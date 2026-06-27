import re

from app.config import settings
from app.db import sqlite as db
from app.db import vectors
from app.llm.client import chat, chat_json, embed
from app.schemas import ChatResponse, Event, RetrievalPlan

PLANNER_SYSTEM = (
    "Convert the user's question into a retrieval plan over a store of AI-research "
    "events. Return JSON only."
)
PLANNER_SCHEMA_HINT = (
    'Return JSON: {"date_range": null or ["YYYY-MM-DD", "YYYY-MM-DD"], '
    '"topics": ["lowercase tags"], "entities": ["names"], "semantic_query": "free text"}'
)

ANSWER_SYSTEM = (
    "Answer ONLY from the provided events. Cite event ids you used as [id]. If the "
    "events don't contain the answer, say you don't have that information. Do not invent."
)

MAX_EVENTS = 12
MAX_HISTORY_TURNS = 5


def _plan(message: str, history: list[dict]) -> RetrievalPlan:
    history_text = "\n".join(f"{h.get('role', 'user')}: {h.get('content', '')}" for h in history[-MAX_HISTORY_TURNS:])
    user = f"CONVERSATION SO FAR:\n{history_text}\n\nQUESTION:\n{message}"
    try:
        raw = chat_json(PLANNER_SYSTEM, user, settings.SUMMARY_MODEL, PLANNER_SCHEMA_HINT)
    except Exception as e:
        print(f"[agentic_rag] planning failed, falling back to plain semantic search: {e}")
        return RetrievalPlan(semantic_query=message)

    date_range = raw.get("date_range")
    return RetrievalPlan(
        date_range=tuple(date_range) if date_range else None,
        topics=raw.get("topics") or [],
        entities=raw.get("entities") or [],
        semantic_query=raw.get("semantic_query") or message,
    )


def _retrieve(plan: RetrievalPlan) -> list[Event]:
    structured = db.get_events_by_filters(
        date_range=plan.date_range, topics=plan.topics, entities=plan.entities,
    ) if (plan.date_range or plan.topics or plan.entities) else []

    semantic: list[Event] = []
    if plan.semantic_query:
        try:
            vec = embed([plan.semantic_query])[0]
            hits = vectors.search(vec, top_k=MAX_EVENTS)
            for hit in hits:
                event = db.get_event_for_item(hit["item_id"])
                if event:
                    semantic.append(event)
        except Exception as e:
            print(f"[agentic_rag] semantic retrieval failed: {e}")

    merged: dict[str, Event] = {}
    for event in structured + semantic:
        merged[event.id] = event
    return list(merged.values())[:MAX_EVENTS]


def _answer(message: str, events: list[Event]) -> ChatResponse:
    if not events:
        return ChatResponse(answer="I don't have that information in my event store yet.", cited_event_ids=[])

    sources_text = "\n\n".join(f"[{e.id}] {e.title}\n{e.summary}" for e in events)
    user = f"EVENTS:\n{sources_text}\n\nQUESTION:\n{message}"
    try:
        answer = chat(ANSWER_SYSTEM, user, settings.SUMMARY_MODEL)
    except Exception as e:
        print(f"[agentic_rag] answer generation failed: {e}")
        return ChatResponse(answer="I ran into an error trying to answer that.", cited_event_ids=[])

    valid_ids = {e.id for e in events}
    cited = [eid for eid in re.findall(r"\[([0-9a-fA-F-]{8,})\]", answer) if eid in valid_ids]
    return ChatResponse(answer=answer, cited_event_ids=cited)


def answer_question(message: str, history: list[dict]) -> ChatResponse:
    plan = _plan(message, history)
    events = _retrieve(plan)
    return _answer(message, events)
