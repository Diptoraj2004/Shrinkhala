from __future__ import annotations

from pydantic import BaseModel

from shrinkhala_swarm import AgentSwarmCore, MockGateway, make_mock_agents


def test_clean_result_is_validated_model_and_has_complete_dict_view():
    result = AgentSwarmCore(make_mock_agents(3), MockGateway()).run("contract test")

    assert isinstance(result, BaseModel)
    assert result.halted_at_turn is None

    payload = result.model_dump(mode="json")
    assert isinstance(payload, dict)
    assert payload["halted_at_turn"] is None
    assert payload["session_id"] == result.session_id
    assert len(payload["events"]) == 3


def test_halted_result_has_integer_halt_field_and_dict_view():
    class Blocked:
        forwarded = False

    class BlockingGateway:
        def ingest_turn(self, _event):
            return Blocked()

    result = AgentSwarmCore(make_mock_agents(3), BlockingGateway()).run("halt test")

    assert result.halted_at_turn == 0
    assert result.model_dump(mode="json")["halted_at_turn"] == 0
    assert len(result.events) == 1
