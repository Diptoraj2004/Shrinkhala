from enum import Enum

from pydantic import BaseModel


class VerificationStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"


class GatewayChainRecord(BaseModel):
    session_id: str
    turn_id: int
    agent_id: str
    recipient_agent_id: str | None = None
    chain_position: int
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
