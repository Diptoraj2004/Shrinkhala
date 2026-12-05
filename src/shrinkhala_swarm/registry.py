"""Serializable agent registry for Shrinkhala Component A."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .core import AgentCard, AgentSpec


def build_agent_registry(
    agents: list[AgentSpec],
) -> list[dict[str, Any]]:
    """Build registry entries without executable agent functions."""

    entries = []

    for agent in agents:
        entries.append(
            {
                "agent_id": agent.agent_id,
                "card": asdict(agent.card),
                "agent_address": agent.agent_address,
            }
        )

    validate_agent_registry(entries)
    return entries


def validate_agent_registry(
    entries: list[dict[str, Any]],
) -> None:
    """Validate registry fields, agent cards and uniqueness."""

    seen_ids = set()
    seen_addresses = set()

    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Each registry entry must be an object.")

        if set(entry) != {"agent_id", "card", "agent_address"}:
            raise ValueError("Invalid agent registry fields.")

        agent_id = entry["agent_id"]
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise ValueError("agent_id must be a non-empty string.")

        if agent_id in seen_ids:
            raise ValueError("Duplicate agent_id in registry.")
        seen_ids.add(agent_id)

        card_data = entry["card"]
        if not isinstance(card_data, dict):
            raise ValueError("card must be an object.")

        if set(card_data) != {"name", "skills", "model"}:
            raise ValueError("Invalid agent card fields.")

        AgentCard(**card_data)

        address = entry["agent_address"]
        if (
            not isinstance(address, str)
            or len(address) != 42
            or not address.startswith("0x")
            or any(
                char not in "0123456789abcdefABCDEF"
                for char in address[2:]
            )
        ):
            raise ValueError("Invalid agent_address format.")

        normalized_address = address.lower()
        if normalized_address in seen_addresses:
            raise ValueError("Duplicate agent_address in registry.")

        seen_addresses.add(normalized_address)


def save_agent_registry(
    path: str | Path,
    agents: list[AgentSpec],
) -> None:
    """Save the agent registry as JSON."""

    entries = build_agent_registry(agents)

    with Path(path).open("w", encoding="utf-8") as file:
        json.dump(entries, file, indent=2)


def load_agent_registry(
    path: str | Path,
) -> list[dict[str, Any]]:
    """Load and validate an existing JSON registry."""

    with Path(path).open("r", encoding="utf-8") as file:
        entries = json.load(file)

    if not isinstance(entries, list):
        raise ValueError("Agent registry must be a JSON array.")

    validate_agent_registry(entries)
    return entries
def load_registry(path: str | Path) -> list[dict[str, Any]]:
    return load_agent_registry(path)