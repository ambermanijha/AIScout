CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY, source TEXT NOT NULL, title TEXT, body TEXT, url TEXT UNIQUE,
  published_at TEXT, raw_meta TEXT, embedding_id TEXT, fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, title TEXT, summary TEXT, summary_model TEXT,
  faithfulness_score REAL, faithfulness_flags TEXT, interest_score REAL,
  interest_reason TEXT, topics TEXT, item_ids TEXT, created_at TEXT, shown INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS nodes (
  id TEXT PRIMARY KEY, type TEXT, name TEXT, canonical_name TEXT, first_seen TEXT
);
CREATE TABLE IF NOT EXISTS edges (
  id TEXT PRIMARY KEY, src_node_id TEXT, dst_node_id TEXT, relation TEXT,
  event_id TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS eval_logs (
  id TEXT PRIMARY KEY, event_id TEXT, metric TEXT, value REAL, logged_at TEXT
);
CREATE TABLE IF NOT EXISTS run_state ( key TEXT PRIMARY KEY, value TEXT );
