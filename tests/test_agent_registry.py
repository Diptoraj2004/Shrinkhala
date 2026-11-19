import json

import pytest

from shrinkhala_swarm import make_mock_agents
from shrinkhala_swarm.registry import (
    build_agent_registry,
    load_agent_registry,
    save_agent_registry,
)


def test_registry_contains_exact_contract_fields():
    entries = build_agent_registry(make_mock_agents(3))

    assert len(entries) == 3

    for entry in entries:
        assert set(entry) == {
            "agent_id",
            "card",
            "agent_address",
        }

        assert set(entry["card"]) == {
            "name",
            "skills",
            "model",
        }


def test_registry_can_be_saved_and_loaded(tmp_path):
    path = tmp_path / "agents.json"

    agents = make_mock_agents(3)

    save_agent_registry(path, agents)
    loaded = load_agent_registry(path)

    assert loaded == build_agent_registry(agents)


def test_registry_rejects_duplicate_agent_ids(tmp_path):
    path = tmp_path / "agents.json"

    entries = build_agent_registry(make_mock_agents(3))
    entries[1]["agent_id"] = entries[0]["agent_id"]

    path.write_text(json.dumps(entries), encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate agent_id"):
        load_agent_registry(path)


def test_registry_rejects_duplicate_addresses(tmp_path):
    path = tmp_path / "agents.json"

    entries = build_agent_registry(make_mock_agents(3))
    entries[1]["agent_address"] = entries[0]["agent_address"]

    path.write_text(json.dumps(entries), encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate agent_address"):
        load_agent_registry(path)