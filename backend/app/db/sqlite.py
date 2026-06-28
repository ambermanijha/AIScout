import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config import settings
from app.schemas import Edge, Event, Item, Node

_conn: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(settings.sqlite_full_path, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
    return _conn


def close_conn() -> None:
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


def migrate() -> None:
    sql_path = Path(__file__).with_name("migrations.sql")
    conn = get_conn()
    conn.executescript(sql_path.read_text())
    conn.commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------- items ----------

def item_exists_by_url(url: str) -> bool:
    row = get_conn().execute("SELECT 1 FROM items WHERE url = ?", (url,)).fetchone()
    return row is not None


def upsert_item(item: Item) -> None:
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO items (id, source, title, body, url, published_at, raw_meta, embedding_id, fetched_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(url) DO UPDATE SET embedding_id = excluded.embedding_id
        """,
        (
            item.id, item.source, item.title, item.body, item.url,
            item.published_at.isoformat(), json.dumps(item.raw_meta),
            item.embedding_id, _now(),
        ),
    )
    conn.commit()


def get_item(item_id: str) -> Item | None:
    row = get_conn().execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    return _row_to_item(row) if row else None


def get_items_by_source(source: str, limit: int = 20) -> list[Item]:
    rows = get_conn().execute(
        "SELECT * FROM items WHERE source = ? ORDER BY published_at DESC LIMIT ?",
        (source, limit),
    ).fetchall()
    return [_row_to_item(r) for r in rows]


def get_recent_items(since: datetime) -> list[Item]:
    rows = get_conn().execute(
        "SELECT * FROM items WHERE published_at >= ? ORDER BY published_at DESC",
        (since.isoformat(),),
    ).fetchall()
    return [_row_to_item(r) for r in rows]


def _row_to_item(row: sqlite3.Row) -> Item:
    return Item(
        id=row["id"], source=row["source"], title=row["title"], body=row["body"],
        url=row["url"], published_at=row["published_at"],
        raw_meta=json.loads(row["raw_meta"] or "{}"), embedding_id=row["embedding_id"],
    )


# ---------- events ----------

def insert_event(event: Event) -> None:
    conn = get_conn()
    conn.execute(
        """
        INSERT OR REPLACE INTO events
        (id, title, summary, summary_model, faithfulness_score, faithfulness_flags,
         interest_score, interest_reason, topics, item_ids, created_at, shown)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event.id, event.title, event.summary, event.summary_model,
            event.faithfulness_score, json.dumps(event.faithfulness_flags),
            event.interest_score, event.interest_reason, json.dumps(event.topics),
            json.dumps(event.item_ids), event.created_at.isoformat(), int(event.shown),
        ),
    )
    conn.commit()


def get_event(event_id: str) -> Event | None:
    row = get_conn().execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    return _row_to_event(row) if row else None


def get_primary_source_item(event: Event) -> Item | None:
    items = [get_item(iid) for iid in event.item_ids]
    items = [it for it in items if it is not None]
    if not items:
        return None
    return min(items, key=lambda it: it.published_at)


def with_source_info(event: Event) -> Event:
    primary = get_primary_source_item(event)
    if primary is not None:
        event.source_url = primary.url
        event.published_at = primary.published_at
    return event


def get_events(limit: int = 50, only_unseen: bool = False, topic: str | None = None,
               min_faithfulness: float | None = None) -> list[Event]:
    q = "SELECT * FROM events WHERE 1=1"
    params: list = []
    if only_unseen:
        q += " AND shown = 0"
    if min_faithfulness is not None:
        q += " AND (faithfulness_score IS NULL OR faithfulness_score >= ?)"
        params.append(min_faithfulness)
    q += " ORDER BY interest_score DESC, created_at DESC"
    rows = get_conn().execute(q, params).fetchall()
    events = [_row_to_event(r) for r in rows]
    if topic:
        events = [e for e in events if topic.lower() in [t.lower() for t in e.topics]]
    return events[:limit]


def items_already_in_event(item_ids: list[str]) -> set[str]:
    rows = get_conn().execute("SELECT item_ids FROM events").fetchall()
    seen: set[str] = set()
    for r in rows:
        seen.update(json.loads(r["item_ids"] or "[]"))
    return seen & set(item_ids)


def get_event_for_item(item_id: str) -> Event | None:
    rows = get_conn().execute("SELECT * FROM events").fetchall()
    for r in rows:
        if item_id in json.loads(r["item_ids"] or "[]"):
            return _row_to_event(r)
    return None


def get_events_by_filters(date_range: tuple[str, str] | None = None,
                           topics: list[str] | None = None,
                           entities: list[str] | None = None) -> list[Event]:
    candidates = get_events(limit=100000)

    if date_range:
        start, end = date_range
        candidates = [e for e in candidates if start <= str(e.created_at) <= end]

    if topics:
        wanted = {t.lower() for t in topics}
        candidates = [e for e in candidates if wanted & {t.lower() for t in e.topics}]

    if entities:
        node_ids = set()
        for name in entities:
            node = find_node_by_name(name)
            if node:
                node_ids.add(node.id)
        if node_ids:
            placeholders = ",".join("?" * len(node_ids))
            rows = get_conn().execute(
                f"SELECT DISTINCT event_id FROM edges WHERE src_node_id IN ({placeholders}) "
                f"OR dst_node_id IN ({placeholders})",
                (*node_ids, *node_ids),
            ).fetchall()
            matching_event_ids = {r["event_id"] for r in rows}
            candidates = [e for e in candidates if e.id in matching_event_ids]
        else:
            candidates = []

    return candidates


def mark_event_seen(event_id: str) -> None:
    conn = get_conn()
    conn.execute("UPDATE events SET shown = 1 WHERE id = ?", (event_id,))
    conn.commit()


def _row_to_event(row: sqlite3.Row) -> Event:
    return Event(
        id=row["id"], title=row["title"], summary=row["summary"],
        summary_model=row["summary_model"], faithfulness_score=row["faithfulness_score"],
        faithfulness_flags=json.loads(row["faithfulness_flags"] or "[]"),
        interest_score=row["interest_score"] or 0.0, interest_reason=row["interest_reason"] or "",
        topics=json.loads(row["topics"] or "[]"), item_ids=json.loads(row["item_ids"] or "[]"),
        created_at=row["created_at"], shown=bool(row["shown"]),
    )


# ---------- nodes / edges ----------

def find_node_by_name(name: str) -> Node | None:
    row = get_conn().execute(
        "SELECT * FROM nodes WHERE LOWER(name) = ? OR LOWER(canonical_name) = ?",
        (name.lower(), name.lower()),
    ).fetchone()
    return _row_to_node(row) if row else None


def get_all_nodes() -> list[Node]:
    rows = get_conn().execute("SELECT * FROM nodes").fetchall()
    return [_row_to_node(r) for r in rows]


def insert_node(node: Node) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO nodes (id, type, name, canonical_name, first_seen) VALUES (?, ?, ?, ?, ?)",
        (node.id, node.type, node.name, node.canonical_name, node.first_seen.isoformat()),
    )
    conn.commit()


def insert_edge(edge: Edge) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO edges (id, src_node_id, dst_node_id, relation, event_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (edge.id, edge.src_node_id, edge.dst_node_id, edge.relation, edge.event_id, edge.created_at.isoformat()),
    )
    conn.commit()


def get_nodes_for_event(event_id: str) -> list[Node]:
    rows = get_conn().execute(
        """
        SELECT DISTINCT n.* FROM nodes n
        JOIN edges e ON n.id = e.src_node_id OR n.id = e.dst_node_id
        WHERE e.event_id = ?
        """,
        (event_id,),
    ).fetchall()
    return [_row_to_node(r) for r in rows]


def query_graph(kind: str) -> list[dict]:
    conn = get_conn()
    if kind == "top_orgs":
        rows = conn.execute(
            """
            SELECT n.name AS org, COUNT(*) AS releases
            FROM edges e JOIN nodes n ON e.src_node_id = n.id
            WHERE e.relation = 'released_by' AND n.type = 'org'
            GROUP BY n.id ORDER BY releases DESC LIMIT 20
            """
        ).fetchall()
        return [dict(r) for r in rows]
    if kind == "new_models":
        rows = conn.execute(
            "SELECT name, canonical_name, first_seen FROM nodes WHERE type = 'model' ORDER BY first_seen DESC LIMIT 20"
        ).fetchall()
        return [dict(r) for r in rows]
    if kind == "beats_baseline":
        rows = conn.execute(
            """
            SELECT s.name AS model, d.name AS benchmark, e.event_id
            FROM edges e
            JOIN nodes s ON e.src_node_id = s.id
            JOIN nodes d ON e.dst_node_id = d.id
            WHERE e.relation = 'beats_on' LIMIT 50
            """
        ).fetchall()
        return [dict(r) for r in rows]
    return []


def _row_to_node(row: sqlite3.Row) -> Node:
    return Node(id=row["id"], type=row["type"], name=row["name"],
                canonical_name=row["canonical_name"], first_seen=row["first_seen"])


# ---------- eval_logs ----------

def log_eval(eval_id: str, event_id: str, metric: str, value: float) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO eval_logs (id, event_id, metric, value, logged_at) VALUES (?, ?, ?, ?, ?)",
        (eval_id, event_id, metric, value, _now()),
    )
    conn.commit()


def get_eval_metrics() -> list[dict]:
    rows = get_conn().execute(
        "SELECT metric, value, logged_at FROM eval_logs ORDER BY logged_at ASC"
    ).fetchall()
    return [dict(r) for r in rows]


# ---------- run_state ----------

def get_run_state(key: str) -> str | None:
    row = get_conn().execute("SELECT value FROM run_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_run_state(key: str, value: str) -> None:
    conn = get_conn()
    conn.execute("INSERT OR REPLACE INTO run_state (key, value) VALUES (?, ?)", (key, value))
    conn.commit()


def get_last_run_at(source: str) -> datetime | None:
    val = get_run_state(f"last_run_at:{source}")
    return datetime.fromisoformat(val) if val else None


def set_last_run_at(source: str, when: datetime) -> None:
    set_run_state(f"last_run_at:{source}", when.isoformat())
