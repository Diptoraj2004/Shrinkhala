import hashlib
import json
import os
from functools import lru_cache
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

from .models import AgentCardAttestation, AuditTrailEntry, SessionSummary, utc_timestamp


@lru_cache(maxsize=1)
def _supabase_client() -> Any:
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError(
            "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_KEY)"
        )

    from supabase import create_client

    return create_client(url, key)


def _event_payload(event: BaseModel | Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(event, BaseModel):
        payload = event.model_dump(mode="json")
    elif isinstance(event, Mapping):
        payload = dict(event)
    else:
        raise TypeError("event must be a Pydantic model or a mapping")

    return json.loads(json.dumps(payload, ensure_ascii=False, allow_nan=False))


def normalize_event(
    event: AuditTrailEntry | BaseModel | Mapping[str, Any],
) -> AuditTrailEntry:
    if isinstance(event, AuditTrailEntry):
        return event

    payload = _event_payload(event)
    if {"triggering_turn_id", "rollback_to_turn_id"} <= payload.keys():
        source_component = "C"
        entry_type = "HEALING_DIRECTIVE"
        turn_id = payload["triggering_turn_id"]
        summary = (
            f"Healing: injection at turn {turn_id}, rolled back to turn "
            f"{payload['rollback_to_turn_id']}."
        )
        if payload.get("affected_turn_ids"):
            summary += f" Affected turns: {payload['affected_turn_ids']}."
        if payload.get("stripped_instruction_summary"):
            summary += f" Detail: {payload['stripped_instruction_summary']}"
    elif {"removed_turn_ids", "rollback_to_turn_id", "new_tip_hash"} <= payload.keys():
        source_component = "B"
        entry_type = "CHAIN_TRUNCATION"
        turn_id = payload["rollback_to_turn_id"]
        summary = (
            f"Chain truncated to turn {turn_id}: "
            f"{len(payload['removed_turn_ids'])} turn(s) removed."
        )
    elif {"agent_id", "raw_output", "metadata"} <= payload.keys():
        source_component = "A"
        entry_type = "AGENT_TURN"
        turn_id = payload.get("turn_id")
        recipient = payload.get("recipient_agent_id") or "final output"
        summary = f"Turn {turn_id}: {payload['agent_id']} to {recipient}."
    elif {"computed_hash", "verification_status"} <= payload.keys():
        source_component = "B"
        entry_type = "HASH_VERIFIED"
        turn_id = payload.get("turn_id")
        summary = (
            f"Turn {turn_id} at chain position {payload.get('chain_position')}: "
            f"{payload['verification_status']}."
        )
    elif {"detection_status", "confidence"} <= payload.keys():
        source_component = "C"
        entry_type = "DETECTION"
        turn_id = payload.get("turn_id")
        summary = (
            f"Injection detection for turn {turn_id}: "
            f"{payload['detection_status']} "
            f"(confidence {float(payload['confidence']):.2f})."
        )
    elif {"event_type", "tx_hash", "block_number"} <= payload.keys():
        source_component = "D"
        entry_type = "CHAIN_EVENT"
        turn_id = payload.get("related_turn_id")
        details = payload.get("details") or {}
        summary = f"Blockchain event: {payload['event_type']}"
        if payload.get("agent_address"):
            summary += f" for {payload['agent_address'][:10]}"
        if "amount" in details:
            summary += f", amount {details['amount']}"
        summary += "."
    else:
        raise ValueError("event does not match a supported Component A-D schema")

    timestamp = (
        payload.get("timestamp")
        if "timestamp" in payload
        else payload.get("timestamp_verified")
    )
    if timestamp is None and source_component != "D":
        raise ValueError("event is missing its required timestamp")
    return AuditTrailEntry(
        session_id=payload.get("session_id"),
        turn_id=turn_id,
        source_component=source_component,
        entry_type=entry_type,
        summary=summary,
        full_payload=payload,
        detection_status=payload.get("detection_status"),
        timestamp=timestamp if timestamp is not None else utc_timestamp(),
    )


def log(entry: AuditTrailEntry | BaseModel | Mapping[str, Any]) -> None:
    normalized = normalize_event(entry)
    _supabase_client().table("audit_trail").insert(
        normalized.model_dump(mode="json", exclude={"seq"})
    ).execute()


def get_timeline(session_id: str, after_seq: int | None = None) -> list[AuditTrailEntry]:
    """Entries of one session in arrival order. With after_seq, only newer entries."""
    query = _supabase_client().table("audit_trail").select("*").eq("session_id", session_id)
    if after_seq is not None:
        query = query.gt("seq", after_seq)
    response = query.order("seq").execute()
    if not isinstance(response.data, list):
        raise RuntimeError("Supabase returned an invalid audit_trail result")
    return [AuditTrailEntry.model_validate(row) for row in response.data]


def list_sessions() -> list[SessionSummary]:
    """One summary per session, most recently active first.

    Fetches only summary columns and pages results so this dashboard operation
    never downloads raw agent outputs or the full audit payload.
    """
    page_size = 500
    offset = 0
    sessions: dict[str, dict[str, Any]] = {}
    while True:
        response = (
            _supabase_client()
            .table("audit_trail")
            .select("session_id,timestamp,entry_type,detection_status")
            .order("seq")
            .range(offset, offset + page_size - 1)
            .execute()
        )
        if not isinstance(response.data, list):
            raise RuntimeError("Supabase returned an invalid audit_trail result")
        for row in response.data:
            if row.get("session_id") is None:
                continue
            info = sessions.setdefault(
                row["session_id"],
                {"first": row["timestamp"], "last": row["timestamp"], "count": 0, "injection": False},
            )
            info["first"] = min(info["first"], row["timestamp"])
            info["last"] = max(info["last"], row["timestamp"])
            info["count"] += 1
            if row["entry_type"] == "DETECTION" and row.get("detection_status") == "CONFIRMED_INJECTION":
                info["injection"] = True
        if len(response.data) < page_size:
            break
        offset += page_size
    summaries = [
        SessionSummary(
            session_id=sid,
            first_timestamp=info["first"],
            last_timestamp=info["last"],
            entry_count=info["count"],
            has_injection=info["injection"],
        )
        for sid, info in sessions.items()
    ]
    return sorted(summaries, key=lambda item: item.last_timestamp, reverse=True)


def attest_agent_card(
    agent_id: str, card: dict[str, Any], agent_address: str
) -> AgentCardAttestation:
    if not all(isinstance(field, str) for field in card):
        raise TypeError("Agent Card field names must be strings")

    canonical_card = json.dumps(
        card,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    card_hash = hashlib.sha256(canonical_card.encode("utf-8")).hexdigest()
    return AgentCardAttestation(
        agent_id=agent_id,
        agent_card_hash=card_hash,
        agent_address=agent_address,
        registered_at=utc_timestamp(),
        card_fields_hashed=sorted(card),
    )
