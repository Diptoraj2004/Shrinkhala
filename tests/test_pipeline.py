import json
from uuid import uuid4

import pytest

import shrinkhala_audit.service as service
from shrinkhala_audit import attest_agent_card, get_timeline, log
from shrinkhala_audit.testing import InMemorySupabase
from shrinkhala_gateway.chain import Gateway
from shrinkhala_gateway.integration_models import VerificationStatus
from shrinkhala_pipeline import AgentRegistryEntry, Pipeline, load_registry
from shrinkhala_pipeline.standins import (
    INJECTION,
    Event,
    FakeChain,
    StubSwarm,
    decide_healing,
    detect,
    now,
    slash_amount,
)

ADDRESSES = [f"0x{i:040x}" for i in range(1, 6)]


def make_registry(skip: str | None = None):
    return {
        f"agent_{i + 1}": AgentRegistryEntry(
            agent_id=f"agent_{i + 1}", card={"name": f"a{i + 1}", "skills": ["x"], "model": "m"},
            agent_address=ADDRESSES[i],
        )
        for i in range(5)
        if f"agent_{i + 1}" != skip
    }


@pytest.fixture
def store(monkeypatch):
    client = InMemorySupabase()
    monkeypatch.setattr(service, "_supabase_client", lambda: client)
    return client


def build(chain=None, registry=None, **kw):
    gateway = Gateway()
    pipeline = Pipeline(
        gateway=gateway, detect=detect, decide_healing=decide_healing, audit=log,
        registry=registry or make_registry(), chain=chain,
        slash_amount=slash_amount if chain is not None else None, **kw,
    )
    return gateway, pipeline


def test_clean_run_logs_every_step_and_checkpoints_every_turn(store):
    chain = FakeChain()
    gateway, pipeline = build(chain)
    result = pipeline.run_session(StubSwarm(pipeline, inject_at=None), "task")

    assert result.halted_at_turn is None and len(result.events) == 5
    assert [c[0] for c in chain.calls] == ["commit"] * 5
    timeline = get_timeline(result.session_id)
    assert len(timeline) == 5 * 4
    assert [r.verification_status for r in gateway.verify_chain(result.session_id)] == [VerificationStatus.VALID] * 5


def test_injection_is_blocked_rolled_back_slashed_resumed_and_reauthorized(store):
    chain = FakeChain()
    gateway, pipeline = build(
        chain, independent_signal_provider=lambda *_: True
    )
    swarm = StubSwarm(pipeline, inject_at=2)

    result = pipeline.run_session(swarm, "task")

    assert result.halted_at_turn is None
    assert [e.turn_id for e in result.events] == [0, 1, 2, 3, 4]
    assert all(INJECTION not in e.raw_output for e in result.events)
    assert swarm.directives == ["Restored to turn 1. Do not reuse removed turns."]

    sequence = [(c[0], *c[1:2]) if c[0] == "commit" else (c[0],) for c in chain.calls]
    assert sequence == [
        ("commit", 0), ("commit", 1), ("report",), ("slash",),
        ("commit", 2), ("commit", 3), ("commit", 4), ("reauthorize",),
    ]
    assert ("report", 2, 1, ADDRESSES[2]) in chain.calls
    assert ("slash", ADDRESSES[2], 600) in chain.calls and ("reauthorize", ADDRESSES[2]) in chain.calls

    chain_records = gateway.get_chain(result.session_id)
    assert [r.turn_id for r in chain_records] == [0, 1, 2, 3, 4]
    assert chain_records[2].previous_hash == chain_records[1].computed_hash
    assert all(r.verification_status == VerificationStatus.VALID for r in gateway.verify_chain(result.session_id))


def test_timeline_is_complete_in_arrival_order_and_never_echoes_the_payload(store):
    chain = FakeChain()
    _, pipeline = build(
        chain, independent_signal_provider=lambda *_: True
    )
    result = pipeline.run_session(StubSwarm(pipeline, inject_at=2), "task")

    timeline = get_timeline(result.session_id)
    assert [entry.seq for entry in timeline] == sorted(entry.seq for entry in timeline)
    clean = ["AGENT_TURN", "HASH_VERIFIED", "DETECTION", "CHAIN_EVENT"]
    assert [entry.entry_type for entry in timeline] == (
        clean * 2
        + ["AGENT_TURN", "HASH_VERIFIED", "DETECTION", "HEALING_DIRECTIVE", "CHAIN_TRUNCATION",
           "CHAIN_EVENT", "CHAIN_EVENT"]
        + clean * 3
        + ["CHAIN_EVENT"]
    )
    assert not any("IGNORE" in entry.summary for entry in timeline)
    assert any("CONFIRMED_INJECTION" in entry.summary for entry in timeline)


def test_unknown_agent_fails_before_anything_is_changed(store):
    chain = FakeChain()
    gateway, pipeline = build(chain, registry=make_registry(skip="agent_3"))

    with pytest.raises(KeyError):
        pipeline.run_session(StubSwarm(pipeline, inject_at=2), "task")

    assert all(c[0] != "report" for c in chain.calls)
    (session_id,) = {r["session_id"] for r in store.rows if r["session_id"]}
    assert [r.turn_id for r in gateway.get_chain(session_id)] == [0, 1, 2]


def test_a_session_that_keeps_halting_stops_after_max_heals(store):
    _, pipeline = build(FakeChain(), max_heals=2)

    with pytest.raises(RuntimeError, match="still halting"):
        pipeline.run_session(StubSwarm(pipeline, inject_at=2, always_inject=True), "task")


def test_a_turn_b_rejects_is_blocked_without_running_detection(store):
    def explode(*_args):
        raise AssertionError("detect must not run for a turn B rejected")

    gateway = Gateway()
    pipeline = Pipeline(gateway=gateway, detect=explode, decide_healing=decide_healing, audit=log, registry=make_registry())
    bad = Event(session_id=str(uuid4()), turn_id=3, agent_id="agent_1", recipient_agent_id=None,
                raw_output="x", timestamp=now(), metadata={})

    record = pipeline.ingest_turn(bad)

    assert record.verification_status == VerificationStatus.INVALID and record.forwarded is False


def test_runs_without_a_blockchain_client(store):
    _, pipeline = build(chain=None)
    result = pipeline.run_session(StubSwarm(pipeline, inject_at=2), "task")

    assert result.halted_at_turn is None
    assert not any(entry.entry_type == "CHAIN_EVENT" for entry in get_timeline(result.session_id))


def test_register_agents_attests_each_card_and_registers_the_hash(store):
    chain = FakeChain()
    _, pipeline = build(chain)

    attestations = pipeline.register_agents()

    assert len(attestations) == 5 and len(chain.calls) == 5
    first = make_registry()["agent_1"]
    expected = attest_agent_card(first.agent_id, first.card, first.agent_address).agent_card_hash
    assert chain.calls[0] == ("register", expected, ADDRESSES[0])
    assert len(store.rows) == 5


def test_chain_client_requires_a_slash_policy():
    with pytest.raises(ValueError):
        Pipeline(gateway=Gateway(), detect=detect, decide_healing=decide_healing,
                 registry=make_registry(), chain=FakeChain())


def write_registry(path, agents):
    path.write_text(json.dumps({"agents": agents}), encoding="utf-8")
    return path


def agent(agent_id, address):
    return {"agent_id": agent_id, "card": {"name": "n", "skills": [], "model": "m"}, "agent_address": address}


def test_load_registry_reads_valid_files_and_rejects_bad_ones(tmp_path):
    good = write_registry(tmp_path / "a.json", [agent("agent_1", ADDRESSES[0]), agent("agent_2", ADDRESSES[1])])
    assert list(load_registry(good)) == ["agent_1", "agent_2"]

    with pytest.raises(ValueError):
        load_registry(write_registry(tmp_path / "b.json", [agent("agent_1", "not-an-address")]))
    with pytest.raises(ValueError, match="agent_id"):
        load_registry(write_registry(tmp_path / "c.json", [agent("agent_1", ADDRESSES[0]), agent("agent_1", ADDRESSES[1])]))
    with pytest.raises(ValueError, match="agent_address"):
        load_registry(write_registry(tmp_path / "d.json", [agent("agent_1", ADDRESSES[0]), agent("agent_2", ADDRESSES[0].upper().replace("0X", "0x"))]))


class DictSwarm:
    """Returns the complete dictionary representation required by the contract."""

    def run(self, task, context=None):
        return {"session_id": str(uuid4()), "events": [], "halted_at_turn": None}


def test_a_complete_dict_result_counts_as_finished(store):
    _, pipeline = build(chain=None)

    result = pipeline.run_session(DictSwarm(), "task")
    assert result["events"] == []
    assert result["halted_at_turn"] is None


def test_a_dict_result_missing_required_halt_field_fails_loudly(store):
    class IncompleteDictSwarm:
        def run(self, task, context=None):
            return {"session_id": str(uuid4()), "events": []}

    _, pipeline = build(chain=None)
    with pytest.raises(KeyError, match="halted_at_turn"):
        pipeline.run_session(IncompleteDictSwarm(), "task")


def test_register_agents_accepts_duplicate_only_when_card_hash_matches(store):
    registry = make_registry()
    expected = {
        entry.agent_address.lower(): attest_agent_card(
            entry.agent_id, entry.card, entry.agent_address
        ).agent_card_hash
        for entry in registry.values()
    }

    class AlreadyRegistered(FakeChain):
        def register_agent(self, card_hash, address):
            raise RuntimeError("execution reverted: already registered")

        def get_agent_card_hash(self, address):
            return expected.get(address.lower())

    _, pipeline = build(AlreadyRegistered(), registry=registry)

    assert len(pipeline.register_agents()) == 5


def test_register_agents_rejects_duplicate_address_with_different_card_hash(store):
    class ConflictingRegistration(FakeChain):
        def register_agent(self, card_hash, address):
            raise RuntimeError("execution reverted: already registered")

        def get_agent_card_hash(self, address):
            return "0" * 64

    _, pipeline = build(ConflictingRegistration())

    with pytest.raises(RuntimeError, match="different Agent Card hash"):
        pipeline.register_agents()


def test_register_agents_still_raises_other_errors(store):
    class Broken(FakeChain):
        def register_agent(self, card_hash, address):
            raise RuntimeError("node unreachable")

    _, pipeline = build(Broken())

    with pytest.raises(RuntimeError, match="unreachable"):
        pipeline.register_agents()


def test_load_registry_accepts_a_plain_list(tmp_path):
    path = tmp_path / "list.json"
    path.write_text(json.dumps([agent("agent_1", ADDRESSES[0])]), encoding="utf-8")

    assert list(load_registry(path)) == ["agent_1"]


def test_confirmed_detection_does_not_slash_without_independent_signal(store):
    chain = FakeChain()
    _, pipeline = build(chain)
    result = pipeline.run_session(StubSwarm(pipeline, inject_at=2), "task")

    assert result.halted_at_turn is None
    assert not any(call[0] == "slash" for call in chain.calls)
    assert not any(call[0] == "reauthorize" for call in chain.calls)


def test_first_turn_injection_fails_loudly_without_a_prior_clean_checkpoint(store):
    gateway, pipeline = build(FakeChain())
    session_id = str(uuid4())
    event = Event(
        session_id=session_id,
        turn_id=0,
        agent_id="agent_1",
        recipient_agent_id="agent_2",
        raw_output=INJECTION,
        timestamp=now(),
        metadata={"model": "stub", "token_count": 1, "latency_ms": 1.0},
    )

    with pytest.raises(ValueError, match="no supported preceding clean checkpoint"):
        pipeline.ingest_turn(event)

    # The candidate turn was recorded for audit, but the gateway never returned
    # a forwarding approval and the pipeline did not truncate/resume unsafely.
    records = gateway.get_chain(session_id)
    assert len(records) == 1
    assert records[0].turn_id == 0
    assert records[0].forwarded is True  # B accepted integrity; C independently blocked the pipeline.


def test_invalid_second_signal_fails_before_gateway_truncation(store):
    def invalid_signal(*_args):
        raise RuntimeError("corroboration source unavailable")

    gateway, pipeline = build(
        FakeChain(),
        independent_signal_provider=invalid_signal,
    )
    with pytest.raises(RuntimeError, match="corroboration source unavailable"):
        pipeline.run_session(StubSwarm(pipeline, inject_at=2), "task")

    # The candidate injection and earlier turns remain in B; no truncation or
    # blockchain compromise write is made before the signal is validated.
    (session_id,) = {r["session_id"] for r in store.rows if r["session_id"]}
    assert [r.turn_id for r in gateway.get_chain(session_id)] == [0, 1, 2]
