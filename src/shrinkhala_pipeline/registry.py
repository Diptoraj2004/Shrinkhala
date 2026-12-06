import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, field_validator

_ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")


class AgentRegistryEntry(BaseModel):
    agent_id: str
    card: dict[str, Any]
    agent_address: str

    @field_validator("agent_address")
    @classmethod
    def validate_address(cls, value: str) -> str:
        if not _ADDRESS.match(value):
            raise ValueError("agent_address must be 0x followed by 40 hex characters")
        return value


def load_registry(path: str | Path) -> dict[str, AgentRegistryEntry]:
    """Read agents.json: a JSON list of entries, or an object with an "agents" list. Rejects duplicate ids and duplicate addresses."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    items = data["agents"] if isinstance(data, dict) else data
    entries = [AgentRegistryEntry.model_validate(item) for item in items]
    if len({e.agent_id for e in entries}) != len(entries):
        raise ValueError("agents.json contains a duplicate agent_id")
    if len({e.agent_address.lower() for e in entries}) != len(entries):
        raise ValueError("agents.json contains a duplicate agent_address")
    return {e.agent_id: e for e in entries}
