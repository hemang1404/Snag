"""SQLite persistence for checks and their event logs.

The event log is the source of truth for the live UI (SSE replays it with Last-Event-ID) and
for a check page opened after the run. State snapshots are written at each status change and
at the end. One writer connection guarded by a lock; WAL so readers never block it.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS checks (
    id TEXT PRIMARY KEY,
    request TEXT NOT NULL,
    status TEXT NOT NULL,
    state TEXT,
    client TEXT,
    llm_cost_usd REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    check_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    type TEXT NOT NULL,
    data TEXT NOT NULL,
    at TEXT NOT NULL,
    PRIMARY KEY (check_id, seq)
);
CREATE INDEX IF NOT EXISTS checks_created ON checks (created_at);
CREATE INDEX IF NOT EXISTS checks_client ON checks (client, created_at);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def path_from_url(url: str) -> str:
    if url.startswith("sqlite:///"):
        return url[len("sqlite:///"):]
    if url in ("sqlite://", ":memory:"):
        return ":memory:"
    raise ValueError("only sqlite:/// URLs are supported")


class Store:
    def __init__(self, url: str = "sqlite:///./snag.db"):
        path = path_from_url(url)
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            if path != ":memory:":
                self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    # -------------------------------------------------------------- writes

    def create(self, check_id: str, request: dict, client: str | None) -> None:
        t = now()
        with self._lock:
            self._db.execute("INSERT INTO checks (id, request, status, client, created_at, updated_at) "
                             "VALUES (?, ?, 'CREATED', ?, ?, ?)", (check_id, json.dumps(request), client, t, t))

    def save_state(self, check_id: str, status: str, state: dict | None, llm_cost_usd: float = 0.0) -> None:
        with self._lock:
            self._db.execute("UPDATE checks SET status = ?, state = COALESCE(?, state), llm_cost_usd = ?, "
                             "updated_at = ? WHERE id = ?",
                             (status, json.dumps(state) if state is not None else None, llm_cost_usd, now(), check_id))

    def add_event(self, check_id: str, seq: int, type_: str, data: dict, at: str) -> None:
        with self._lock:
            self._db.execute("INSERT OR IGNORE INTO events (check_id, seq, type, data, at) VALUES (?, ?, ?, ?, ?)",
                             (check_id, seq, type_, json.dumps(data, default=str), at))

    def mark_interrupted(self) -> int:
        """Checks that were running when the server stopped can't be resumed (the sandbox and
        graph checkpoint lived in that process)."""
        with self._lock:
            cur = self._db.execute(
                "UPDATE checks SET status = 'FAILED', updated_at = ? "
                "WHERE status NOT IN ('DONE', 'FAILED', 'CANCELLED')", (now(),))
            return cur.rowcount

    # -------------------------------------------------------------- reads

    def get(self, check_id: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM checks WHERE id = ?", (check_id,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["request"] = json.loads(d["request"])
        d["state"] = json.loads(d["state"]) if d["state"] else None
        return d

    def events(self, check_id: str, after: int = 0) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT seq, type, data, at FROM events WHERE check_id = ? AND seq > ? "
                                    "ORDER BY seq", (check_id, after)).fetchall()
        return [{"seq": r["seq"], "type": r["type"], "data": json.loads(r["data"]), "at": r["at"]} for r in rows]

    def recent(self, limit: int = 20) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT id, request, status, created_at FROM checks "
                                    "ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r["id"], "request": json.loads(r["request"]), "status": r["status"],
                 "created_at": r["created_at"]} for r in rows]

    def count_since(self, client: str, since: str) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM checks WHERE client = ? AND created_at >= ?",
                                    (client, since)).fetchone()[0]

    def spend_since(self, since: str) -> float:
        with self._lock:
            return float(self._db.execute("SELECT COALESCE(SUM(llm_cost_usd), 0) FROM checks WHERE created_at >= ?",
                                          (since,)).fetchone()[0])
