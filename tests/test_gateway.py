from __future__ import annotations

import hashlib
import json
from uuid import uuid4

import pytest

from shrinkhala_gateway import (
    AgentTurnEvent,
    VerificationStatus,
    compute_link_hash,
    get_chain,
    ingest_turn,
    truncate_chain,
)


def make_event(session_id: str, turn_id: int) -> AgentTurnEvent:
    return AgentTurnEvent(
        session_id=session_id,
        turn_id=turn_id,
        agent_id=f"agent_{turn_id}",
        recipient_agent_id=None,
        raw_output=f"output {turn_id}",
        timestamp=f"2026-10-18T14:32:{turn_id:02d}.512Z",
        metadata={"model": "test", "token_count": turn_id + 1, "latency_ms": 1.5},
    )


def test_ingest_builds_hash_chain_using_frozen_formula() -> None:
    session_id = str(uuid4())
    events = [make_event(session_id, turn_id) for turn_id in range(5)]

    records = [ingest_turn(event) for event in events]
    chain = get_chain(session_id)

    assert [record.chain_position for record in records] == list(range(5))
    assert [record.turn_id for record in chain] == list(range(5))
    assert chain[0].previous_hash == "GENESIS"
    assert all(
        chain[index].previous_hash == chain[index - 1].computed_hash
        for index in range(1, len(chain))
    )
    assert all(record.verification_status == VerificationStatus.VALID for record in chain)
    assert all(record.forwarded for record in chain)

    event = events[3]
    payload = {
        "version": 2,
        "previous_hash": chain[2].computed_hash,
        "session_id": event.session_id,
        "turn_id": event.turn_id,
        "agent_id": event.agent_id,
        "recipient_agent_id": event.recipient_agent_id,
        "raw_output": event.raw_output,
        "timestamp": event.timestamp,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    independent_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert compute_link_hash(chain[2].computed_hash, event) == independent_hash
    assert chain[3].computed_hash == independent_hash
    assert chain[3].hash_version == 2


def test_truncate_chain_removes_later_turns_and_preserves_tip() -> None:
    session_id = str(uuid4())
    for turn_id in range(5):
        ingest_turn(make_event(session_id, turn_id))
    expected_tip = get_chain(session_id)[2].computed_hash

    result = truncate_chain(session_id, rollback_to_turn_id=2)

    assert result.removed_turn_ids == [3, 4]
    assert result.new_tip_hash == expected_tip
    assert [record.turn_id for record in get_chain(session_id)] == [0, 1, 2]

    replacement = ingest_turn(make_event(session_id, 3))
    assert replacement.previous_hash == expected_tip
    assert replacement.chain_position == 3


def test_ingest_rejects_non_sequential_turn_without_mutating_chain() -> None:
    session_id = str(uuid4())
    ingest_turn(make_event(session_id, 0))

    rejected = ingest_turn(make_event(session_id, 2))

    assert rejected.verification_status == VerificationStatus.INVALID
    assert rejected.forwarded is False
    assert [record.turn_id for record in get_chain(session_id)] == [0]


def test_truncate_rejects_missing_target_without_mutating_chain() -> None:
    session_id = str(uuid4())
    ingest_turn(make_event(session_id, 0))

    with pytest.raises(ValueError, match="not in the chain"):
        truncate_chain(session_id, rollback_to_turn_id=1)

    assert [record.turn_id for record in get_chain(session_id)] == [0]


def test_event_requires_contract_metadata_and_utc_timestamp() -> None:
    payload = make_event(str(uuid4()), 0).model_dump()
    payload["metadata"] = {"model": "test", "token_count": 1}
    with pytest.raises(ValueError, match="metadata is missing"):
        AgentTurnEvent.model_validate(payload)

    payload["metadata"] = {"model": "test", "token_count": 1, "latency_ms": 1.0}
    payload["timestamp"] = "2026-10-18T14:32:07+00:00"
    with pytest.raises(ValueError, match="end with 'Z'"):
        AgentTurnEvent.model_validate(payload)
