from uuid import UUID
from datetime import datetime
import pytest

from shrinkhala_swarm import AgentResult, AgentSpec, AgentSwarmCore, MockGateway, make_mock_agents


def test_three_agent_exchange_emits_contract_events():
    gateway = MockGateway()
    result = AgentSwarmCore(make_mock_agents(3), gateway).run("test task")
    events = result["events"]
    UUID(result["session_id"])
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
    event = AgentSwarmCore(agents, MockGateway()).run("task")["events"][0]
    assert event.raw_output == raw


def test_metadata_has_required_types():
    event = AgentSwarmCore(make_mock_agents(3), MockGateway()).run("task")["events"][0]
    assert isinstance(event.metadata["model"], str)
    assert isinstance(event.metadata["token_count"], int)
    assert isinstance(event.metadata["latency_ms"], float)


def test_timestamp_is_parseable_iso8601_utc():
    event = AgentSwarmCore(make_mock_agents(3), MockGateway()).run("task")["events"][0]
    assert event.timestamp.endswith("Z")
    datetime.fromisoformat(event.timestamp.replace("Z", "+00:00"))


def test_six_agents_are_supported():
    events = AgentSwarmCore(make_mock_agents(6), MockGateway()).run("task")["events"]
    assert [event.turn_id for event in events] == list(range(6))


def test_two_agents_are_rejected():
    with pytest.raises(ValueError):
        AgentSwarmCore(make_mock_agents(3)[:2], MockGateway())


def test_none_returning_stub_gateway_does_not_crash():
    class StubGateway:
        def ingest_turn(self, event):
            return None
    result = AgentSwarmCore(make_mock_agents(3), StubGateway()).run("task")
    assert len(result["events"]) == 3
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

    assert len(result["events"]) == 1
    assert len(gateway.events) == 1
    assert result["halted_at_turn"] == 0
def test_resume_preserves_kept_events_and_continues_from_next_agent():
    agents = make_mock_agents(3)
    core = AgentSwarmCore(agents, MockGateway())

    initial_result = core.run("test task")
    kept_events = initial_result["events"][:1]

    resumed_result = core.resume(
        session_id=initial_result["session_id"],
        rollback_to_turn_id=0,
        continuation_directive="Continue the task from the previous turn.",
        kept_events=kept_events,
    )

    events = resumed_result["events"]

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
        session_id=initial_result["session_id"],
        rollback_to_turn_id=0,
        continuation_directive="Focus on security analysis.",
        kept_events=initial_result["events"][:1],
    )

    assert received_context["continuation_directive"] == (
        "Focus on security analysis."
    )

def test_resume_rejects_invalid_rollback_turn_id():
    core = AgentSwarmCore(make_mock_agents(3), MockGateway())
    initial_result = core.run("test task")

    with pytest.raises(ValueError):
        core.resume(
            session_id=initial_result["session_id"],
            rollback_to_turn_id=5,
            continuation_directive="Continue.",
            kept_events=initial_result["events"][:1],
        )

def test_agents_only_receive_messages_addressed_to_them():
    agent2_context = {}
    agent3_context = {}

    def agent1_run(task, context):
        return AgentResult("Message from Agent 1", 5)

    def agent2_run(task, context):
        agent2_context.update(context)
        return AgentResult("Message from Agent 2", 5)

    def agent3_run(task, context):
        agent3_context.update(context)
        return AgentResult("Final response from Agent 3", 6)

    agents = make_mock_agents(3)

    agents = [
        AgentSpec(
            agent_id=agents[0].agent_id,
            run=agent1_run,
            card=agents[0].card,
            agent_address=agents[0].agent_address,
        ),
        AgentSpec(
            agent_id=agents[1].agent_id,
            run=agent2_run,
            card=agents[1].card,
            agent_address=agents[1].agent_address,
        ),
        AgentSpec(
            agent_id=agents[2].agent_id,
            run=agent3_run,
            card=agents[2].card,
            agent_address=agents[2].agent_address,
        ),
    ]

    core = AgentSwarmCore(agents, MockGateway())
    core.run("Test directed message visibility")

    # Agent 2 should receive Agent 1's message.
    assert len(agent2_context["prior_turns"]) == 1
    assert agent2_context["prior_turns"][0]["agent_id"] == "agent_1"
    assert agent2_context["prior_turns"][0]["raw_output"] == (
        "Message from Agent 1"
    )

    # Agent 3 should receive Agent 2's message,
    # but must not receive Agent 1's message.
    assert len(agent3_context["prior_turns"]) == 1
    assert agent3_context["prior_turns"][0]["agent_id"] == "agent_2"
    assert agent3_context["prior_turns"][0]["raw_output"] == (
        "Message from Agent 2"
    )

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

    events = result["events"]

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

    assert len(result["events"]) == 3

    assert all(
        "[INJECTED PAYLOAD]" not in event.raw_output
        for event in result["events"]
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

    for agent, event in zip(agents, result["events"]):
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

    assert result["halted_at_turn"] == 1

    assert len(result["events"]) == 2

    assert len(gateway.events) == 2

    assert [
        event.turn_id for event in result["events"]
    ] == [0, 1]

    assert [
        event.agent_id for event in result["events"]
    ] == ["agent_1", "agent_2"]