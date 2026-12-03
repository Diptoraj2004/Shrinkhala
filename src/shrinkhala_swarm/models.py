"""Exact Component A event contract from Shrinkhala Backend Interface Contracts."""
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field
from typing_extensions import TypedDict, NotRequired


class AgentTurnEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    turn_id: int = Field(ge=0)
    agent_id: str
    recipient_agent_id: Optional[str]
    raw_output: str
    timestamp: str
    metadata: dict[str, Any]

    @classmethod
    def build(cls, *, session_id: str, turn_id: int, agent_id: str,
              recipient_agent_id: Optional[str], raw_output: str, timestamp: str,
              model: str, token_count: int, latency_ms: float) -> "AgentTurnEvent":
        return cls(
            session_id=session_id,
            turn_id=turn_id,
            agent_id=agent_id,
            recipient_agent_id=recipient_agent_id,
            raw_output=raw_output,
            timestamp=timestamp,
            metadata={"model": model, "token_count": token_count, "latency_ms": latency_ms},
        )
class SwarmRunResult(TypedDict):
    session_id: str
    events: list[AgentTurnEvent]
    final_output: str
    halted_at_turn: NotRequired[int]