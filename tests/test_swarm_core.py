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
    agents[0] = AgentSpec("agent_1", lambda task, context: AgentResult(raw, 4), "test-model")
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
        "agent_1",
        lambda task, context: AgentResult("", 0),
        "test-model"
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