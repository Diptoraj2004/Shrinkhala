from __future__ import annotations

from typing import Any

import pytest

import shrinkhala_audit.service as service
from shrinkhala_audit import AuditTrailEntry, attest_agent_card, get_timeline, log

SESSION_ID = "a1b2c3d4-e5f6-4789-a012-3456789abcde"


class FakeResponse:
    def __init__(self, data: list[dict[str, Any]] | None = None) -> None:
        self.data = data or []


class FakeQuery:
    def __init__(self, rows: list[dict[str, Any]], table: str) -> None:
        self.rows = rows
        self.table_name = table
        self.action = "select"
        self.filters: list[tuple[str, Any]] = []
        self.ordering: list[str] = []
        self.inserted: dict[str, Any] | None = None

    def insert(self, row: dict[str, Any]) -> FakeQuery:
        self.action = "insert"
        self.inserted = row
        return self

    def select(self, _columns: str) -> FakeQuery:
        self.action = "select"
        return self

    def eq(self, column: str, value: Any) -> FakeQuery:
        self.filters.append((column, value))
        return self

    def order(self, column: str) -> FakeQuery:
        self.ordering.append(column)
        return self

    def execute(self) -> FakeResponse:
        if self.action == "insert":
            assert self.inserted is not None
            self.rows.append(self.inserted)
            return FakeResponse([self.inserted])
        result = [
            row
            for row in self.rows
            if all(row.get(column) == value for column, value in self.filters)
        ]
        for column in reversed(self.ordering):
            result.sort(key=lambda row: row[column])
        return FakeResponse(result)


class FakeSupabase:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def table(self, name: str) -> FakeQuery:
        assert name == "audit_trail"
        return FakeQuery(self.rows, name)


@pytest.fixture
def fake_supabase(monkeypatch: pytest.MonkeyPatch) -> FakeSupabase:
    client = FakeSupabase()
    monkeypatch.setattr(service, "_supabase_client", lambda: client)
    return client


def test_log_normalizes_component_events_without_losing_payload(
    fake_supabase: FakeSupabase,
) -> None:
    events = [
        {
            "session_id": SESSION_ID,
            "turn_id": 0,
            "agent_id": "agent_1",
            "recipient_agent_id": None,
            "raw_output": "Hello",
            "timestamp": "2026-10-18T14:32:07.512Z",
            "metadata": {"model": "test", "token_count": 1, "latency_ms": 2.0},
        },
        {
            "session_id": SESSION_ID,
            "turn_id": 0,
            "chain_position": 0,
            "computed_hash": "a" * 64,
            "previous_hash": "GENESIS",
            "verification_status": "VALID",
            "forwarded": True,
            "timestamp_verified": "2026-10-18T14:32:07.601Z",
        },
        {
            "session_id": SESSION_ID,
            "turn_id": 0,
            "detection_status": "CLEAN",
            "confidence": 0.01,
            "detector_version": "test-v1",
            "timestamp": "2026-10-18T14:32:08.001Z",
        },
        {
            "event_type": "AGENT_REGISTERED",
            "tx_hash": "0x" + "b" * 64,
            "block_number": 10,
            "session_id": None,
            "related_turn_id": None,
            "agent_address": "0x1234",
            "details": {},
        },
    ]

    for event in events:
        log(event)

    assert len(fake_supabase.rows) == 4
    assert [row["source_component"] for row in fake_supabase.rows] == [
        "A",
        "B",
        "C",
        "D",
    ]
    assert [row["entry_type"] for row in fake_supabase.rows] == [
        "AGENT_TURN",
        "HASH_VERIFIED",
        "DETECTION",
        "CHAIN_EVENT",
    ]
    for expected, row in zip(events, fake_supabase.rows, strict=True):
        assert row["full_payload"] == expected


def test_get_timeline_returns_mixed_entries_in_timestamp_order(
    fake_supabase: FakeSupabase,
) -> None:
    late = {
        "entry_id": "f46d6dc4-6454-46b3-8db0-6c47ea0d85b0",
        "session_id": SESSION_ID,
        "turn_id": 2,
        "source_component": "C",
        "entry_type": "DETECTION",
        "summary": "Detection.",
        "full_payload": {"detection_status": "CLEAN"},
        "timestamp": "2026-10-18T14:32:09.000Z",
    }
    early = {
        "entry_id": "f46d6dc4-6454-46b3-8db0-6c47ea0d85b1",
        "session_id": SESSION_ID,
        "turn_id": 1,
        "source_component": "A",
        "entry_type": "AGENT_TURN",
        "summary": "Turn.",
        "full_payload": {"raw_output": "Hello"},
        "timestamp": "2026-10-18T14:32:07.000Z",
    }
    unrelated = {**early, "session_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}
    fake_supabase.rows.extend([late, unrelated, early])

    timeline = get_timeline(SESSION_ID)

    assert [entry.timestamp for entry in timeline] == [
        "2026-10-18T14:32:07.000Z",
        "2026-10-18T14:32:09.000Z",
    ]
    assert [entry.source_component for entry in timeline] == ["A", "C"]


def test_log_accepts_canonical_entry(fake_supabase: FakeSupabase) -> None:
    entry = AuditTrailEntry(
        session_id=SESSION_ID,
        turn_id=1,
        source_component="A",
        entry_type="AGENT_TURN",
        summary="  Agent turn\ncompleted. ",
        full_payload={"raw_output": "hello"},
        timestamp="2026-10-18T14:32:07+00:00",
    )

    log(entry)

    assert fake_supabase.rows[0]["entry_id"] == str(entry.entry_id)
    assert fake_supabase.rows[0]["summary"] == "Agent turn completed."
    assert fake_supabase.rows[0]["timestamp"] == "2026-10-18T14:32:07.000Z"


def test_log_rejects_missing_component_timestamp(
    fake_supabase: FakeSupabase,
) -> None:
    event = {
        "session_id": SESSION_ID,
        "turn_id": 0,
        "agent_id": "agent_1",
        "recipient_agent_id": None,
        "raw_output": "Hello",
        "metadata": {"model": "test", "token_count": 1, "latency_ms": 2.0},
    }

    with pytest.raises(ValueError, match="missing its required timestamp"):
        log(event)

    assert fake_supabase.rows == []


def test_log_normalizes_healing_directive(fake_supabase: FakeSupabase) -> None:
    event = {
        "session_id": SESSION_ID,
        "triggering_turn_id": 4,
        "rollback_to_turn_id": 2,
        "reason": "Confirmed injection.",
        "stripped_instruction_summary": "Embedded redirection attempt.",
        "timestamp": "2026-10-18T14:32:08.050Z",
    }

    log(event)

    assert fake_supabase.rows[0]["source_component"] == "C"
    assert fake_supabase.rows[0]["entry_type"] == "HEALING_DIRECTIVE"
    assert fake_supabase.rows[0]["turn_id"] == 4
    assert fake_supabase.rows[0]["full_payload"] == event


def test_attest_agent_card_is_deterministic_and_lists_hashed_fields() -> None:
    first = attest_agent_card(
        "agent_1",
        {"name": "Researcher", "capabilities": ["search", "summarize"]},
        "0x1234",
    )
    second = attest_agent_card(
        "agent_1",
        {"capabilities": ["search", "summarize"], "name": "Researcher"},
        "0x1234",
    )

    assert first.agent_card_hash == second.agent_card_hash
    assert len(first.agent_card_hash) == 64
    assert first.card_fields_hashed == ["capabilities", "name"]


def test_log_rejects_unknown_event_schema(fake_supabase: FakeSupabase) -> None:
    with pytest.raises(ValueError, match="supported Component A-D schema"):
        log({"foo": "bar", "timestamp": "2026-10-18T14:32:07Z"})

    assert fake_supabase.rows == []


def test_entry_rejects_non_uuid_session_id() -> None:
    with pytest.raises(ValueError):
        AuditTrailEntry(
            session_id="session_1",
            source_component="A",
            entry_type="AGENT_TURN",
            summary="x",
            full_payload={},
            timestamp="2026-10-18T14:32:07Z",
        )
