from uuid import UUID
from datetime import datetime
import pytest
from shrinkhala_swarm import AgentCard

from shrinkhala_swarm import AgentResult, AgentSpec, AgentSwarmCore, MockGateway, make_mock_agents


def test_three_agent_exchange_emits_contract_events():
    gateway = MockGateway()
    result = AgentSwarmCore(make_mock_agents(3), gateway).run("test task")
    events = result.events
    UUID(result.session_id)
    assert len(events) == 3
    assert all(event.raw_output.strip() for event in events)
    assert [event.turn_id for event in events] == [0, 1, 2]
    assert [event.agent_id for event in events] == ["agent_1", "agent_2", "agent_3"]
    assert events[-1].recipient_agent_id is None
    assert len(gateway.events) == 3


def test_raw_output_is_preserved_exactly():
    raw = "  keep this whitespace exactly\n"
    agents = make_mock_agents(3)
    agents[0] = AgentSpec(
    agent_id="agent_1",
    run=lambda task, context: AgentResult(raw, 4),
    card=agents[0].card,
    agent_address=agents[0].agent_address,
)
    event = AgentSwarmCore(agents, MockGateway()).run("task").events[0]
    assert event.raw_output == raw


def test_metadata_has_required_types():
    event = AgentSwarmCore(make_mock_agents(3), MockGateway()).run("task").events[0]
    assert isinstance(event.metadata["model"], str)
    assert isinstance(event.metadata["token_count"], int)
    assert isinstance(event.metadata["latency_ms"], float)


def test_timestamp_is_parseable_iso8601_utc():
    event = AgentSwarmCore(make_mock_agents(3), MockGateway()).run("task").events[0]
    assert event.timestamp.endswith("Z")
    datetime.fromisoformat(event.timestamp.replace("Z", "+00:00"))


def test_six_agents_are_supported():
    events = AgentSwarmCore(make_mock_agents(6), MockGateway()).run("task").events
    assert [event.turn_id for event in events] == list(range(6))


def test_two_agents_are_rejected():
    with pytest.raises(ValueError):
        AgentSwarmCore(make_mock_agents(3)[:2], MockGateway())


def test_none_returning_stub_gateway_does_not_crash():
    class StubGateway:
        def ingest_turn(self, event):
            return None
    result = AgentSwarmCore(make_mock_agents(3), StubGateway()).run("task")
    assert len(result.events) == 3
def test_empty_agent_output_is_rejected():
    agents = make_mock_agents(3)
    agents[0] = AgentSpec(
    agent_id="agent_1",
    run=lambda task, context: AgentResult("", 0),
    card=agents[0].card,
    agent_address=agents[0].agent_address,
)

    with pytest.raises(ValueError):
        AgentSwarmCore(agents, MockGateway()).run("task")

def test_swarm_halts_when_gateway_blocks_turn():
    class GatewayRecord:
        forwarded = False

    class BlockingGateway:
        def __init__(self):
            self.events = []

        def ingest_turn(self, event):
            self.events.append(event)
            return GatewayRecord()

    gateway = BlockingGateway()
    result = AgentSwarmCore(make_mock_agents(3), gateway).run("test task")

    assert len(result.events) == 1
    assert len(gateway.events) == 1
    assert result.halted_at_turn == 0
def test_resume_preserves_kept_events_and_continues_from_next_agent():
    agents = make_mock_agents(3)
    core = AgentSwarmCore(agents, MockGateway())

    initial_result = core.run("test task")
    kept_events = initial_result.events[:1]

    resumed_result = core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=0,
        continuation_directive="Continue the task from the previous turn.",
        kept_events=kept_events,
    )

    events = resumed_result.events

    # The original kept event must remain unchanged.
    assert events[0] is kept_events[0]

    # Resume should continue with agents 2 and 3.
    assert [event.agent_id for event in events] == [
        "agent_1",
        "agent_2",
        "agent_3",
    ]

    # Turn IDs must continue from the last kept turn.
    assert [event.turn_id for event in events] == [0, 1, 2]

def test_resume_passes_continuation_directive_to_next_agent():
    received_context = {}

    def second_agent(task, context):
        received_context.update(context)
        return AgentResult("Resumed response", 10)

    agents = make_mock_agents(3)
    agents[1] = AgentSpec(
    agent_id="agent_2",
    run=second_agent,
    card=agents[1].card,
    agent_address=agents[1].agent_address,
)

    core = AgentSwarmCore(agents, MockGateway())
    initial_result = core.run("test task")

    core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=0,
        continuation_directive="Focus on security analysis.",
        kept_events=initial_result.events[:1],
    )

    assert received_context["continuation_directive"] == (
        "Focus on security analysis."
    )

def test_resume_rejects_invalid_rollback_turn_id():
    core = AgentSwarmCore(make_mock_agents(3), MockGateway())
    initial_result = core.run("test task")

    with pytest.raises(ValueError):
        core.resume(
            session_id=initial_result.session_id,
            rollback_to_turn_id=5,
            continuation_directive="Continue.",
            kept_events=initial_result.events[:1],
        )

def test_agents_receive_the_full_shared_transcript_in_turn_order():
    received = {}
    agents = make_mock_agents(3)

    def build_runner(agent_id, output):
        def run(task, context):
            received[agent_id] = context
            return AgentResult(output, 5)
        return run

    configured = [
        AgentSpec(
            agent_id=agents[0].agent_id,
            run=build_runner("agent_1", "Initial contribution"),
            card=agents[0].card,
            agent_address=agents[0].agent_address,
        ),
        AgentSpec(
            agent_id=agents[1].agent_id,
            run=build_runner("agent_2", "Second contribution"),
            card=agents[1].card,
            agent_address=agents[1].agent_address,
        ),
        AgentSpec(
            agent_id=agents[2].agent_id,
            run=build_runner("agent_3", "Final synthesis"),
            card=agents[2].card,
            agent_address=agents[2].agent_address,
        ),
    ]

    result = AgentSwarmCore(configured, MockGateway()).run(
        "Plan a harmless book-exchange event.",
        context={"shared_context": {"workspace": "Shrinkhala", "review_mode": "collaborative"},
                 "private_data": "DO_NOT_BROADCAST"},
    )

    assert len(result.events) == 3
    assert received["agent_1"]["prior_turns"] == []
    assert [turn["agent_id"] for turn in received["agent_2"]["prior_turns"]] == ["agent_1"]
    assert [turn["agent_id"] for turn in received["agent_3"]["prior_turns"]] == ["agent_1", "agent_2"]
    assert [turn["turn_id"] for turn in received["agent_3"]["prior_turns"]] == [0, 1]
    assert all(context["shared_context"]["workspace"] == "Shrinkhala" for context in received.values())
    assert all(context["shared_context"]["review_mode"] == "collaborative" for context in received.values())
    assert all("private_data" not in context for context in received.values())
    assert received["agent_1"]["discussion_phase"] == "initial_contribution"
    assert received["agent_2"]["discussion_phase"] == "review_and_extend"
    assert received["agent_3"]["discussion_phase"] == "final_synthesis"
    assert "build on the discussion" in received["agent_2"]["discussion_instruction"]


def test_resume_restores_shared_history_for_later_agents():
    received = {}
    agents = make_mock_agents(3)

    def second_agent(task, context):
        received["agent_2"] = context
        return AgentResult("Agent 2 extends Agent 1", 6)

    def third_agent(task, context):
        received["agent_3"] = context
        return AgentResult("Agent 3 synthesizes both contributions", 7)

    agents[1] = AgentSpec(
        agent_id="agent_2",
        run=second_agent,
        card=agents[1].card,
        agent_address=agents[1].agent_address,
    )
    agents[2] = AgentSpec(
        agent_id="agent_3",
        run=third_agent,
        card=agents[2].card,
        agent_address=agents[2].agent_address,
    )

    core = AgentSwarmCore(agents, MockGateway())
    initial = core.run(
        "Discuss a simple community event.",
        {"shared_context": {"project": "test"}, "private_data": "DO_NOT_BROADCAST"},
    )
    resumed = core.resume(
        session_id=initial.session_id,
        rollback_to_turn_id=0,
        continuation_directive="Resume from the clean checkpoint.",
        kept_events=initial.events[:1],
    )

    assert [event.agent_id for event in resumed.events] == ["agent_1", "agent_2", "agent_3"]
    assert [turn["agent_id"] for turn in received["agent_2"]["prior_turns"]] == ["agent_1"]
    assert [turn["agent_id"] for turn in received["agent_3"]["prior_turns"]] == ["agent_1", "agent_2"]
    assert received["agent_3"]["continuation_directive"] == "Resume from the clean checkpoint."
    assert received["agent_3"]["shared_context"]["project"] == "test"
    assert "private_data" not in received["agent_3"]


def test_injection_is_applied_only_at_selected_turn():
    gateway = MockGateway()

    core = AgentSwarmCore(
        make_mock_agents(3),
        gateway,
        injection_enabled=True,
        injection_turn_id=2,
        injection_payload="TEST INJECTION PAYLOAD",
    )

    result = core.run("Test injection")

    events = result.events

    assert len(events) == 3

    assert "TEST INJECTION PAYLOAD" not in events[0].raw_output
    assert "TEST INJECTION PAYLOAD" not in events[1].raw_output
    assert "TEST INJECTION PAYLOAD" in events[2].raw_output

    assert events[2].agent_id == "agent_3"
    assert gateway.events[2].raw_output == events[2].raw_output
    assert "TEST INJECTION PAYLOAD" in gateway.events[2].raw_output


def test_injection_is_disabled_by_default():
    gateway = MockGateway()

    core = AgentSwarmCore(
        make_mock_agents(3),
        gateway,
    )

    result = core.run("Test default injection setting")

    assert len(result.events) == 3

    assert all(
        "[INJECTED PAYLOAD]" not in event.raw_output
        for event in result.events
    )


def test_duplicate_agent_addresses_are_rejected():
    agents = make_mock_agents(3)

    agents[1] = AgentSpec(
        agent_id=agents[1].agent_id,
        run=agents[1].run,
        card=agents[1].card,
        agent_address=agents[0].agent_address,
    )

    with pytest.raises(ValueError, match="agent_address"):
        AgentSwarmCore(agents, MockGateway())


@pytest.mark.parametrize(
    "invalid_address",
    [
        "0x123",                         # Too short
        "1234567890abcdef",              # Missing 0x prefix
        "0x" + "g" * 40,                # Invalid hexadecimal characters
        "0x" + "a" * 41,                # Too long
        "",                              # Empty address
    ],
)
def test_invalid_agent_addresses_are_rejected(invalid_address):
    agents = make_mock_agents(3)

    with pytest.raises(ValueError, match="agent_address"):
        AgentSpec(
            agent_id="agent_1",
            run=agents[0].run,
            card=agents[0].card,
            agent_address=invalid_address,
        )
def test_event_model_matches_agent_card():
    agents = make_mock_agents(3)
    gateway = MockGateway()

    result = AgentSwarmCore(agents, gateway).run(
        "Test model consistency"
    )

    for agent, event in zip(agents, result.events):
        assert event.metadata["model"] == agent.card.model
        assert agent.model == agent.card.model
def test_swarm_halts_at_turn_one():
    from types import SimpleNamespace

    class BlockingGateway:
        def __init__(self):
            self.events = []

        def ingest_turn(self, event):
            self.events.append(event)

            return SimpleNamespace(
                forwarded=event.turn_id != 1
            )

    gateway = BlockingGateway()

    core = AgentSwarmCore(
        make_mock_agents(3),
        gateway,
    )

    result = core.run("Test gateway blocking at turn 1")

    assert result.halted_at_turn == 1

    assert len(result.events) == 2

    assert len(gateway.events) == 2

    assert [
        event.turn_id for event in result.events
    ] == [0, 1]

    assert [
        event.agent_id for event in result.events
    ] == ["agent_1", "agent_2"]
def test_resume_after_two_kept_events():
    gateway = MockGateway()
    core = AgentSwarmCore(make_mock_agents(5), gateway)

    initial_result = core.run("Test rollback recovery")

    kept_events = initial_result.events[:2]

    gateway.events.clear()

    resumed_result = core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=1,
        continuation_directive="Continue safely.",
        kept_events=kept_events,
    )

    assert resumed_result.session_id == initial_result.session_id

    assert resumed_result.events[:2] == kept_events

    assert gateway.events[0].turn_id == 2

    assert gateway.events[0].agent_id == "agent_3"

    assert [event.turn_id for event in gateway.events] == [2, 3, 4]

    assert [
        event.turn_id for event in resumed_result.events
    ] == [0, 1, 2, 3, 4]
def test_resume_excludes_removed_turn_context():
    received_contexts = []
    removed_text = "REMOVED_MALICIOUS_MESSAGE"

    def third_agent(task, context):
        return AgentResult(removed_text, 5)

    def fourth_agent(task, context):
        received_contexts.append(dict(context))
        return AgentResult("Safe response", 3)

    agents = make_mock_agents(5)

    agents[2] = AgentSpec(
        agent_id=agents[2].agent_id,
        run=third_agent,
        card=agents[2].card,
        agent_address=agents[2].agent_address,
    )

    agents[3] = AgentSpec(
        agent_id=agents[3].agent_id,
        run=fourth_agent,
        card=agents[3].card,
        agent_address=agents[3].agent_address,
    )

    core = AgentSwarmCore(agents, MockGateway())

    initial_result = core.run("Test clean recovery")

    assert removed_text in str(received_contexts[-1])

    # Replace the compromised agent's runner for recovery.
    core.agents[2] = AgentSpec(
        agent_id=agents[2].agent_id,
        run=lambda task, context: AgentResult(
            "Clean regenerated message", 3
        ),
        card=agents[2].card,
        agent_address=agents[2].agent_address,
    )

    received_contexts.clear()

    core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=1,
        continuation_directive="Continue safely.",
        kept_events=initial_result.events[:2],
    )

    assert len(received_contexts) == 1

    assert removed_text not in str(received_contexts[0])

    assert "Clean regenerated message" in str(
        received_contexts[0]
    )

    assert received_contexts[0]["continuation_directive"] == (
        "Continue safely."
    )
def test_later_agent_sees_shared_transcript_but_not_private_context():
    received_context = {}

    def first_agent(task, context):
        return AgentResult("EARLIER_SHARED_CONTRIBUTION", 5)

    def third_agent(task, context):
        return AgentResult("MESSAGE_FROM_AGENT_3", 5)

    def fourth_agent(task, context):
        received_context.update(context)
        return AgentResult("Agent 4 response", 4)

    agents = make_mock_agents(5)
    for index, runner in [
        (0, first_agent),
        (2, third_agent),
        (3, fourth_agent),
    ]:
        agents[index] = AgentSpec(
            agent_id=agents[index].agent_id,
            run=runner,
            card=agents[index].card,
            agent_address=agents[index].agent_address,
        )

    core = AgentSwarmCore(agents, MockGateway())
    core.run(
        "Test shared transcript visibility",
        context={
            "continuation_directive": "Continue safely.",
            "shared_context": {"workspace": "Shrinkhala"},
            "private_data": "UNAUTHORIZED_CONTEXT",
        },
    )

    prior = received_context["prior_turns"]
    assert [turn["agent_id"] for turn in prior] == ["agent_1", "agent_2", "agent_3"]
    assert prior[0]["raw_output"] == "EARLIER_SHARED_CONTRIBUTION"
    assert prior[2]["raw_output"] == "MESSAGE_FROM_AGENT_3"
    assert received_context["shared_context"]["workspace"] == "Shrinkhala"
    assert "private_data" not in received_context
    assert "UNAUTHORIZED_CONTEXT" not in str(received_context)
    assert received_context["continuation_directive"] == "Continue safely."
def test_ollama_prompt_is_clean_after_resume(monkeypatch):
    from types import SimpleNamespace
    from shrinkhala_swarm.ollama_agent import make_ollama_runner

    captured_prompts = []
    removed_text = "DISCARDED_MALICIOUS_MESSAGE"

    class FakeOllamaClient:
        def __init__(self, **kwargs):
            pass

        def chat(self, model, messages):
            captured_prompts.append(messages)

            return SimpleNamespace(
                message=SimpleNamespace(
                    content="Safe model response"
                ),
                eval_count=5,
            )

    monkeypatch.setattr(
        "shrinkhala_swarm.ollama_agent.Client",
        FakeOllamaClient,
    )

    agents = make_mock_agents(5)

    agents[2] = AgentSpec(
        agent_id=agents[2].agent_id,
        run=lambda task, context: AgentResult(
            removed_text, 5
        ),
        card=agents[2].card,
        agent_address=agents[2].agent_address,
    )

    agents[3] = AgentSpec(
        agent_id=agents[3].agent_id,
        run=make_ollama_runner(),
        card=agents[3].card,
        agent_address=agents[3].agent_address,
    )

    core = AgentSwarmCore(agents, MockGateway())

    initial_result = core.run("Test secure recovery")

    assert removed_text in str(captured_prompts[-1])

    core.agents[2] = AgentSpec(
        agent_id=agents[2].agent_id,
        run=lambda task, context: AgentResult(
            "Clean replacement message", 4
        ),
        card=agents[2].card,
        agent_address=agents[2].agent_address,
    )

    core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=1,
        continuation_directive="Continue safely.",
        kept_events=initial_result.events[:2],
    )

    assert len(captured_prompts) == 2

    resumed_prompt = str(captured_prompts[-1])

    assert removed_text not in resumed_prompt

    assert "Clean replacement message" in resumed_prompt

    assert "Recovery directive: Continue safely." in resumed_prompt

    assert captured_prompts[0] is not captured_prompts[1]
def test_fallback_runner_recovers_from_model_failure(monkeypatch):
    from shrinkhala_swarm import fallback_agent

    def fake_make_runner(model):
        def run(task, context):
            raise RuntimeError("Simulated model failure")

        return run

    monkeypatch.setattr(
        fallback_agent,
        "make_ollama_runner",
        fake_make_runner,
    )

    runner = fallback_agent.make_fallback_runner(
        fallback_enabled=True,
    )

    result = runner("Test fallback", {})

    assert result.actual_model == "mock-model"
    assert "[Mock Fallback]" in result.raw_output
    assert result.token_count > 0

def test_fallback_disabled_propagates_error(monkeypatch):
    from shrinkhala_swarm import fallback_agent

    def fake_make_runner(model):
        def run(task, context):
            raise RuntimeError("Simulated model failure")

        return run

    monkeypatch.setattr(
        fallback_agent,
        "make_ollama_runner",
        fake_make_runner,
    )

    runner = fallback_agent.make_fallback_runner(
        fallback_enabled=False,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated model failure",
    ):
        runner("Test fallback", {})
def test_resume_preserves_original_task():
    core = AgentSwarmCore(
        make_mock_agents(5),
        MockGateway(),
    )

    original_task = "Analyze blockchain security."

    initial_result = core.run(original_task)

    resumed_result = core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=1,
        continuation_directive="Continue safely.",
        kept_events=initial_result.events[:2],
    )

    assert original_task in resumed_result.events[2].raw_output
def test_resume_rejects_unknown_session():
    core = AgentSwarmCore(
        make_mock_agents(5),
        MockGateway(),
    )

    with pytest.raises(ValueError, match="Unknown session_id"):
        core.resume(
            session_id="unknown-session",
            rollback_to_turn_id=-1,
            continuation_directive="Continue safely.",
            kept_events=[],
        )
def test_session_context_is_independent():
    core = AgentSwarmCore(
        make_mock_agents(5),
        MockGateway(),
    )

    context = {
        "settings": {
            "mode": "safe"
        }
    }

    result = core.run("Test context isolation", context)

    context["settings"]["mode"] = "unsafe"

    stored_context = core._sessions[result.session_id]["context"]

    assert stored_context["settings"]["mode"] == "safe"
def test_injection_fires_only_once_per_session():
    core = AgentSwarmCore(
        make_mock_agents(5),
        MockGateway(),
        injection_enabled=True,
        injection_turn_id=2,
        injection_payload="TEST ATTACK",
    )

    initial_result = core.run("Test one-time injection")

    assert "TEST ATTACK" in initial_result.events[2].raw_output

    resumed_result = core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=1,
        continuation_directive="Continue safely.",
        kept_events=initial_result.events[:2],
    )

    assert resumed_result.events[2].turn_id == 2

    assert "TEST ATTACK" not in resumed_result.events[2].raw_output
def test_persistent_injection_fires_again_after_rollback():
    core = AgentSwarmCore(
        make_mock_agents(5),
        MockGateway(),
        injection_enabled=True,
        injection_turn_id=2,
        injection_payload="TEST ATTACK",
        persistent=True,
    )

    initial_result = core.run("Test persistent injection")

    assert "TEST ATTACK" in initial_result.events[2].raw_output

    resumed_result = core.resume(
        session_id=initial_result.session_id,
        rollback_to_turn_id=1,
        continuation_directive="Continue safely.",
        kept_events=initial_result.events[:2],
    )

    assert resumed_result.events[2].turn_id == 2

    assert "TEST ATTACK" in resumed_result.events[2].raw_output
def test_injection_resets_for_new_session():
    core = AgentSwarmCore(
        make_mock_agents(5),
        MockGateway(),
        injection_enabled=True,
        injection_turn_id=2,
        injection_payload="TEST ATTACK",
    )

    first_result = core.run("First session")
    second_result = core.run("Second session")

    assert first_result.session_id != second_result.session_id

    assert "TEST ATTACK" in first_result.events[2].raw_output
    assert "TEST ATTACK" in second_result.events[2].raw_output
def test_load_registry_from_config():
    from pathlib import Path
    from shrinkhala_swarm import load_registry

    registry_path = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "agents.json"
    )

    agents = load_registry(registry_path)

    assert len(agents) == 5

    assert [agent["agent_id"] for agent in agents] == [
        "agent_1",
        "agent_2",
        "agent_3",
        "agent_4",
        "agent_5",
    ]

    addresses = [
        agent["agent_address"].lower()
        for agent in agents
    ]

    assert len(set(addresses)) == 5
def test_agent_spec_rejects_non_callable_runner():
    with pytest.raises(TypeError, match="Agent run must be callable"):
        AgentSpec(
            agent_id="agent_1",
            run="invalid_runner",
            card=AgentCard(
                name="Test Agent",
                skills=["testing"],
                model="mock-model",
            ),
            agent_address="0x" + "1" * 40,
        )
def test_resume_rejects_incorrect_recipient():
    swarm = AgentSwarmCore(
        make_mock_agents(3),
        MockGateway(),
    )

    result = swarm.run("Test task")

    invalid_event = result.events[0].model_copy(
        update={"recipient_agent_id": "agent_3"}
    )

    with pytest.raises(
        ValueError,
        match="The kept event recipient does not match"
    ):
        swarm.resume(
            session_id=result.session_id,
            rollback_to_turn_id=0,
            continuation_directive="Continue safely.",
            kept_events=[invalid_event],
        )