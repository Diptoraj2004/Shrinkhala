"""Shared types from the interface contract (Section 0 and Section 4), plus AgentState."""
from enum import Enum
from typing import Optional
from pydantic import BaseModel


class VerificationStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"


class DetectionStatus(str, Enum):
    CLEAN = "CLEAN"
    FLAGGED = "FLAGGED"
    CONFIRMED_INJECTION = "CONFIRMED_INJECTION"


class ChainEventType(str, Enum):
    AGENT_REGISTERED = "AGENT_REGISTERED"
    CHECKPOINT_COMMITTED = "CHECKPOINT_COMMITTED"
    COMPROMISE_REPORTED = "COMPROMISE_REPORTED"
    REAUTHORIZED = "REAUTHORIZED"
    SLASHED = "SLASHED"
    AGENT_CARD_HASHED = "AGENT_CARD_HASHED"


class BlockchainEventRecord(BaseModel):
    event_type: ChainEventType
    tx_hash: str                    # "0x" + 64 hex chars
    block_number: int
    session_id: Optional[str]       # None for AGENT_REGISTERED / AGENT_CARD_HASHED
    related_turn_id: Optional[int]
    agent_address: Optional[str]
    details: dict                   # always contains "gas_used"
    timestamp: str                  # ISO 8601 UTC with Z


class AgentState(BaseModel):
    """What the frontend reads for one agent (get_agent_state)."""
    authorized: bool
    stake: int
    last_checkpoint: Optional[str]  # 64 hex chars, or None if never re-authorized
