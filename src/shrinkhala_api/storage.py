"""SQLite-backed persistence for local Shrinkhala demonstration sessions.

SQLite stores session/audit display data. Component B remains authoritative for
cryptographic hash-chain verification; this module does not create a second
hash chain or claim that SQLite is tamper-proof.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def default_database_path() -> Path:
    configured = os.environ.get("SHRINKHALA_DB_PATH")
    if configured:
        return Path(configured).expanduser().resolve()
    return PROJECT_ROOT / "data" / "shrinkhala.sqlite3"


class SQLiteSessionStore:
    """Small SQLite repository with one transaction per saved session."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path).expanduser().resolve() if path else default_database_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    created_on TEXT NOT NULL,
                    meta_json TEXT NOT NULL,
                    verification_json TEXT NOT NULL,
                    entry_count INTEGER NOT NULL DEFAULT 0,
                    saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS audit_events (
                    session_id TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    entry_id TEXT NOT NULL,
                    turn_id INTEGER,
                    source_component TEXT NOT NULL,
                    entry_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    event_json TEXT NOT NULL,
                    PRIMARY KEY (session_id, seq),
                    UNIQUE (session_id, entry_id),
                    FOREIGN KEY (session_id)
                        REFERENCES sessions(session_id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_audit_events_session_type
                    ON audit_events(session_id, entry_type);

                CREATE INDEX IF NOT EXISTS idx_audit_events_session_turn
                    ON audit_events(session_id, turn_id);
                """
            )

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )

    def save_session(self, session: dict[str, Any]) -> None:
        session_id = str(session.get("session_id", "")).strip()
        created_on = str(session.get("created_on", "")).strip()
        entries = session.get("entries")
        meta = session.get("meta")
        verification = session.get("verification")

        if not session_id or not created_on:
            raise ValueError("session must include session_id and created_on")
        if not isinstance(entries, list):
            raise ValueError("session entries must be a list")
        if not isinstance(meta, dict) or not isinstance(verification, dict):
            raise ValueError("session must include meta and verification objects")

        event_rows = []
        for index, event in enumerate(entries, start=1):
            if not isinstance(event, dict):
                raise ValueError(f"session entry {index} must be an object")
            seq = event.get("seq", index)
            if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
                raise ValueError(f"session entry {index} has an invalid sequence number")
            event_rows.append(
                (
                    session_id,
                    seq,
                    str(event.get("entry_id") or f"{session_id}:{seq}"),
                    event.get("turn_id"),
                    str(event.get("source_component") or "unknown"),
                    str(event.get("entry_type") or "unknown"),
                    str(event.get("timestamp") or ""),
                    str(event.get("summary") or ""),
                    self._json(event),
                )
            )

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO sessions (
                    session_id, created_on, meta_json, verification_json,
                    entry_count, saved_at
                )
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(session_id) DO UPDATE SET
                    created_on=excluded.created_on,
                    meta_json=excluded.meta_json,
                    verification_json=excluded.verification_json,
                    entry_count=excluded.entry_count,
                    saved_at=CURRENT_TIMESTAMP
                """,
                (
                    session_id, created_on, self._json(meta),
                    self._json(verification), len(event_rows),
                ),
            )
            connection.execute(
                "DELETE FROM audit_events WHERE session_id = ?", (session_id,)
            )
            connection.executemany(
                """
                INSERT INTO audit_events (
                    session_id, seq, entry_id, turn_id, source_component,
                    entry_type, timestamp, summary, event_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                event_rows,
            )

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            session = connection.execute(
                """
                SELECT session_id, created_on, meta_json, verification_json
                FROM sessions WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()
            if session is None:
                return None
            events = connection.execute(
                """
                SELECT event_json FROM audit_events
                WHERE session_id = ? ORDER BY seq ASC
                """,
                (session_id,),
            ).fetchall()

        return {
            "session_id": session["session_id"],
            "created_on": session["created_on"],
            "meta": json.loads(session["meta_json"]),
            "entries": [json.loads(row["event_json"]) for row in events],
            "verification": json.loads(session["verification_json"]),
        }

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT session_id, created_on, entry_count, meta_json
                FROM sessions ORDER BY saved_at DESC, created_on DESC
                """
            ).fetchall()

        return [
            {
                "session_id": row["session_id"],
                "created_on": row["created_on"],
                "entry_count": row["entry_count"],
                "components": json.loads(row["meta_json"]).get("components", {}),
            }
            for row in rows
        ]
