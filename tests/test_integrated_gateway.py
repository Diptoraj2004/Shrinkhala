import hashlib
import json

import pytest

from shrinkhala_gateway.chain import GENESIS, Gateway, compute_link_hash
from shrinkhala_gateway.integration_models import VerificationStatus

SESSION = "a1b2c3d4-e5f6-4789-a012-3456789abcde"
OTHER_SESSION = "b2c3d4e5-f6a7-4890-b123-456789abcdef"


def make_event(turn_id, session_id=SESSION, text=None):
    return {
        "session_id": session_id,
        "turn_id": turn_id,
        "agent_id": f"agent_{turn_id + 1}",
        "recipient_agent_id": f"agent_{turn_id + 2}" if turn_id < 4 else None,
        "raw_output": text if text is not None else f"output {turn_id}",
        "timestamp": f"2026-10-18T14:32:0{turn_id}.000Z",
        "metadata": {"model": "m", "token_count": 1, "latency_ms": 1.0},
    }


@pytest.fixture
def gateway():
    gw = Gateway()
    for turn in range(5):
        gw.ingest_turn(make_event(turn))
    return gw


def test_chain_positions_links_and_genesis(gateway):
    chain = gateway.get_chain(SESSION)
    assert [r.chain_position for r in chain] == [0, 1, 2, 3, 4]
    assert chain[0].previous_hash == GENESIS == "GENESIS"
    for before, after in zip(chain, chain[1:]):
        assert after.previous_hash == before.computed_hash
    assert all(r.verification_status == VerificationStatus.VALID and r.forwarded for r in chain)


def test_hash_matches_independent_recomputation_of_the_contract_formula(gateway):
    event = make_event(0)
    payload = {
        "version": 2,
        "previous_hash": "GENESIS",
        "session_id": SESSION,
        "turn_id": 0,
        "agent_id": "agent_1",
        "recipient_agent_id": "agent_2",
        "raw_output": "output 0",
        "timestamp": "2026-10-18T14:32:00.000Z",
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    expected = hashlib.sha256(canonical.encode()).hexdigest()
    assert gateway.get_chain(SESSION)[0].computed_hash == expected
    assert compute_link_hash("GENESIS", event) == expected
    assert len(gateway.get_chain(SESSION)[0].computed_hash) == 64


def test_records_carry_sender_and_recipient(gateway):
    chain = gateway.get_chain(SESSION)
    assert (chain[2].agent_id, chain[2].recipient_agent_id) == ("agent_3", "agent_4")
    assert chain[4].recipient_agent_id is None


def test_truncate_removes_later_turns_and_the_chain_continues_from_the_new_tip(gateway):
    tip_before = gateway.get_chain(SESSION)[2].computed_hash
    result = gateway.truncate_chain(SESSION, 2)
    assert result.removed_turn_ids == [3, 4]
    assert result.new_tip_hash == tip_before
    assert [r.turn_id for r in gateway.get_chain(SESSION)] == [0, 1, 2]

    resumed = gateway.ingest_turn(make_event(3, text="clean replacement"))
    assert resumed.verification_status == VerificationStatus.VALID
    assert resumed.previous_hash == tip_before
    assert resumed.chain_position == 3


def test_truncate_to_the_tip_removes_nothing(gateway):
    assert gateway.truncate_chain(SESSION, 4).removed_turn_ids == []


def test_truncate_rejects_unknown_session_and_unknown_turn(gateway):
    with pytest.raises(ValueError):
        gateway.truncate_chain(OTHER_SESSION, 0)
    with pytest.raises(ValueError):
        gateway.truncate_chain(SESSION, 9)


@pytest.mark.parametrize("bad_turn", [0, 2, 7])
def test_out_of_order_or_repeated_turns_are_invalid_blocked_and_not_stored(gateway, bad_turn):
    record = gateway.ingest_turn(make_event(bad_turn, text="late"))
    assert record.verification_status == VerificationStatus.INVALID
    assert record.forwarded is False
    assert len(gateway.get_chain(SESSION)) == 5


def test_first_turn_must_be_zero():
    gw = Gateway()
    assert gw.ingest_turn(make_event(1)).verification_status == VerificationStatus.INVALID
    assert gw.get_chain(SESSION) == []


def test_verify_chain_detects_tampering_from_the_broken_link_onward(gateway):
    assert all(r.verification_status == VerificationStatus.VALID for r in gateway.verify_chain(SESSION))
    gateway._events[SESSION][2]["recipient_agent_id"] = "attacker-controlled-agent"
    statuses = [r.verification_status.value for r in gateway.verify_chain(SESSION)]
    assert statuses == ["VALID", "VALID", "INVALID", "INVALID", "INVALID"]


def test_a_tampered_tip_blocks_new_turns():
    gw = Gateway()
    gw.ingest_turn(make_event(0))
    gw._events[SESSION][0]["raw_output"] = "tampered"
    record = gw.ingest_turn(make_event(1))
    assert record.verification_status == VerificationStatus.INVALID and not record.forwarded


def test_sessions_are_independent(gateway):
    other = gateway.ingest_turn(make_event(0, session_id=OTHER_SESSION))
    assert other.previous_hash == GENESIS and other.chain_position == 0
    assert len(gateway.get_chain(SESSION)) == 5


def test_changing_the_callers_event_after_ingest_does_not_change_the_chain():
    gw = Gateway()
    event = make_event(0)
    gw.ingest_turn(event)
    event["raw_output"] = "changed afterwards"
    assert gw.verify_chain(SESSION)[0].verification_status == VerificationStatus.VALID


def test_get_chain_returns_detached_records(gateway):
    returned = gateway.get_chain(SESSION)
    returned.clear()
    assert len(gateway.get_chain(SESSION)) == 5

    returned = gateway.get_chain(SESSION)
    with pytest.raises(Exception):
        returned[0].computed_hash = "f" * 64
    assert gateway.get_chain(SESSION)[0].computed_hash != "f" * 64


def test_accepts_objects_with_attributes_not_only_dicts():
    from types import SimpleNamespace

    gw = Gateway()
    record = gw.ingest_turn(SimpleNamespace(**make_event(0)))
    assert record.turn_id == 0 and record.forwarded
