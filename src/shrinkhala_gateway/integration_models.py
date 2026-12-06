from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class VerificationStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"


class GatewayChainRecord(BaseModel):
    """Immutable, provenance-complete record emitted by the canonical gateway."""

    model_config = ConfigDict(frozen=True)

    session_id: str
    turn_id: int = Field(ge=0)
    agent_id: str
    # Required field; None explicitly means this turn has no downstream recipient.
    recipient_agent_id: str | None
    chain_position: int = Field(ge=0)
    hash_version: int = Field(default=2, ge=1)
    computed_hash: str
    previous_hash: str
    verification_status: VerificationStatus
    forwarded: bool
    timestamp_verified: str


class ChainTruncationResult(BaseModel):
    session_id: str
    rollback_to_turn_id: int
    removed_turn_ids: list[int]
    new_tip_hash: str
    timestamp: str
