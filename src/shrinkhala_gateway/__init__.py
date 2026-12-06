"""Public Component B API, backed by one canonical gateway implementation."""
from .models import AgentTurnEvent
from .integration_models import ChainTruncationResult, GatewayChainRecord, VerificationStatus
from .chain import (
    HASH_VERSION,
    Gateway,
    compute_link_hash,
    get_chain,
    ingest_turn,
    truncate_chain,
    verify_chain,
)

__all__ = [
    "AgentTurnEvent", "ChainTruncationResult", "Gateway", "GatewayChainRecord",
    "HASH_VERSION", "VerificationStatus", "compute_link_hash", "get_chain",
    "ingest_turn", "truncate_chain", "verify_chain",
]
