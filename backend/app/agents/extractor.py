import uuid
from datetime import datetime, timezone

from app.config import settings
from app.db import sqlite as db
from app.llm.client import chat_json, embed
from app.schemas import Edge, Event, Node

SYSTEM = (
    "Extract AI-ecosystem entities and relations from this event. Entity types: "
    "model, org, benchmark, paper, dataset, person. Relation examples: released_by, "
    "beats_on, introduced_in, evaluated_on, builds_on. Return JSON only."
)

SCHEMA_HINT = (
    'Return JSON: {"nodes":[{"type":"model|org|benchmark|paper|dataset|person","name":".."}], '
    '"edges":[{"src":"..","dst":"..","relation":".."}]}'
)

LINK_SIM_THRESHOLD = 0.9
VALID_TYPES = {"model", "org", "benchmark", "paper", "dataset", "person"}


class NodeLinker:
    def __init__(self):
        self._vectors: dict[str, list[float]] = {}
        for node in db.get_all_nodes():
            self._vectors[node.id] = embed([node.canonical_name])[0]

    def link_or_create(self, name: str, node_type: str) -> str | None:
        name = (name or "").strip()
        if not name or node_type not in VALID_TYPES:
            return None

        existing = db.find_node_by_name(name)
        if existing:
            return existing.id

        vec = embed([name])[0]
        best_id, best_score = None, -1.0
        for node_id, node_vec in self._vectors.items():
            score = sum(a * b for a, b in zip(vec, node_vec))
            if score > best_score:
                best_id, best_score = node_id, score
        if best_id is not None and best_score >= LINK_SIM_THRESHOLD:
            return best_id

        node = Node(
            id=str(uuid.uuid4()), type=node_type, name=name, canonical_name=name,
            first_seen=datetime.now(timezone.utc),
        )
        db.insert_node(node)
        self._vectors[node.id] = vec
        return node.id


def run_extractor(events: list[Event]) -> list[Event]:
    linker = NodeLinker()
    for event in events:
        if not event.summary:
            continue
        user = f"EVENT:\n{event.title}\n{event.summary}"
        try:
            result = chat_json(SYSTEM, user, settings.SUMMARY_MODEL, SCHEMA_HINT)
        except Exception as e:
            print(f"[extractor] failed for event {event.id}: {e}")
            continue

        name_to_id: dict[str, str] = {}
        for n in result.get("nodes", []) or []:
            node_id = linker.link_or_create(n.get("name", ""), n.get("type", ""))
            if node_id:
                name_to_id[n.get("name", "").strip()] = node_id

        for e in result.get("edges", []) or []:
            src_name = (e.get("src") or "").strip()
            dst_name = (e.get("dst") or "").strip()
            relation = e.get("relation")
            if not src_name or not dst_name or not relation:
                continue
            src_id = name_to_id.get(src_name) or linker.link_or_create(src_name, "model")
            dst_id = name_to_id.get(dst_name) or linker.link_or_create(dst_name, "model")
            if not src_id or not dst_id:
                continue
            db.insert_edge(Edge(
                id=str(uuid.uuid4()), src_node_id=src_id, dst_node_id=dst_id,
                relation=relation, event_id=event.id, created_at=datetime.now(timezone.utc),
            ))
    return events
