"""SQLite storage for items, the profile and generated looks."""
import functools
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, category TEXT NOT NULL, name TEXT NOT NULL,
    colours TEXT NOT NULL, pattern TEXT NOT NULL, occasions TEXT NOT NULL, formality INTEGER NOT NULL,
    season TEXT NOT NULL, shade TEXT, notes TEXT NOT NULL DEFAULT '', times_worn INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS profile (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS looks (id TEXT PRIMARY KEY, data TEXT NOT NULL, event TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS captures (id TEXT PRIMARY KEY, look_id TEXT, pose_id TEXT, created_at REAL NOT NULL);
"""

JSON_FIELDS = ("colours", "occasions")
EDITABLE = {"kind", "category", "name", "colours", "pattern", "occasions", "formality", "season", "shade", "notes"}
DEFAULT_PROFILE: dict[str, Any] = {"undertone": "neutral", "styles": [], "avoid": [], "note": ""}


def new_id() -> str:
    return secrets.token_hex(4)


def locked(method):
    """Serialise access to the shared connection: FastAPI calls sync routes from many threads at once."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


class Database:
    def __init__(self, path: Path) -> None:
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    @locked
    def close(self) -> None:
        self.conn.close()

    @staticmethod
    def _item(row: sqlite3.Row) -> dict:
        item = dict(row)
        for field in JSON_FIELDS:
            item[field] = json.loads(item[field])
        return item

    @locked
    def add_item(self, fields: dict) -> dict:
        item_id = new_id()
        values = {**fields, "id": item_id, "created_at": time.time(), "times_worn": 0}
        row = {k: json.dumps(v) if k in JSON_FIELDS else v for k, v in values.items()}
        cols = ", ".join(row)
        self.conn.execute(f"INSERT INTO items ({cols}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
        self.conn.commit()
        return self.get_item(item_id)  # type: ignore[return-value]

    @locked
    def get_item(self, item_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return self._item(row) if row else None

    @locked
    def list_items(self, kind: str | None = None) -> list[dict]:
        query, args = "SELECT * FROM items", ()
        if kind:
            query, args = query + " WHERE kind = ?", (kind,)
        rows = self.conn.execute(query + " ORDER BY created_at DESC", args).fetchall()
        return [self._item(r) for r in rows]

    @locked
    def update_item(self, item_id: str, changes: dict) -> dict | None:
        changes = {k: v for k, v in changes.items() if k in EDITABLE}
        if changes:
            row = {k: json.dumps(v) if k in JSON_FIELDS else v for k, v in changes.items()}
            sets = ", ".join(f"{k} = ?" for k in row)
            self.conn.execute(f"UPDATE items SET {sets} WHERE id = ?", [*row.values(), item_id])
            self.conn.commit()
        return self.get_item(item_id)

    @locked
    def delete_item(self, item_id: str) -> bool:
        cur = self.conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        self.conn.commit()
        return cur.rowcount > 0

    @locked
    def increment_worn(self, item_ids: list[str]) -> None:
        self.conn.executemany("UPDATE items SET times_worn = times_worn + 1 WHERE id = ?", [(i,) for i in item_ids])
        self.conn.commit()

    @locked
    def get_profile(self) -> dict:
        profile = dict(DEFAULT_PROFILE)
        for row in self.conn.execute("SELECT key, value FROM profile"):
            profile[row["key"]] = json.loads(row["value"])
        return profile

    @locked
    def set_profile(self, values: dict) -> dict:
        for key, value in values.items():
            if key in DEFAULT_PROFILE:
                self.conn.execute("INSERT OR REPLACE INTO profile (key, value) VALUES (?, ?)", (key, json.dumps(value)))
        self.conn.commit()
        return self.get_profile()

    @locked
    def save_looks(self, looks: list[dict], event: dict) -> list[dict]:
        saved = []
        for look in looks:
            look = {**look, "id": new_id()}
            self.conn.execute("INSERT INTO looks (id, data, event, created_at) VALUES (?, ?, ?, ?)",
                              (look["id"], json.dumps(look), json.dumps(event), time.time()))
            saved.append(look)
        self.conn.commit()
        return saved

    @locked
    def get_look(self, look_id: str) -> dict | None:
        row = self.conn.execute("SELECT data, event FROM looks WHERE id = ?", (look_id,)).fetchone()
        if not row:
            return None
        return {**json.loads(row["data"]), "event": json.loads(row["event"])}

    @locked
    def add_capture(self, look_id: str | None, pose_id: str | None) -> dict:
        capture = {"id": new_id(), "look_id": look_id, "pose_id": pose_id, "created_at": time.time()}
        self.conn.execute("INSERT INTO captures (id, look_id, pose_id, created_at) VALUES (:id, :look_id, :pose_id, :created_at)", capture)
        self.conn.commit()
        return capture

    @locked
    def list_captures(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM captures ORDER BY created_at DESC")]

    @locked
    def has_capture(self, capture_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM captures WHERE id = ?", (capture_id,)).fetchone() is not None
