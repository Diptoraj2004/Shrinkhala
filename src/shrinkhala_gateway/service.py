import hashlib
from threading import RLock

from .models import (
    AgentTurnEvent,
    ChainTruncationResult,
    GatewayChainRecord,
    VerificationStatus,
    utc_timestamp,
)

GENESIS_HASH = "GENESIS"

_chains: dict[str, list[GatewayChainRecord]] = {}
_chains_lock = RLock()


def compute_link_hash(previous_hash: str, event: AgentTurnEvent) -> str:
    """Hash the frozen Component B payload in its contract-defined field order."""
    payload = (
        f"{previous_hash}|{event.session_id}|{event.turn_id}|{event.agent_id}|"
        f"{event.raw_output}|{event.timestamp}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def ingest_turn(event: AgentTurnEvent) -> GatewayChainRecord:
    if not isinstance(event, AgentTurnEvent):
        raise TypeError("event must be an AgentTurnEvent")

    with _chains_lock:
        chain = _chains.setdefault(event.session_id, [])
        expected_turn_id = len(chain)
        if event.turn_id != expected_turn_id:
            raise ValueError(
                f"expected turn_id {expected_turn_id} for session "
                f"{event.session_id}, got {event.turn_id}"
            )

        previous_hash = chain[-1].computed_hash if chain else GENESIS_HASH
        record = GatewayChainRecord(
            session_id=event.session_id,
            turn_id=event.turn_id,
            chain_position=len(chain),
            computed_hash=compute_link_hash(previous_hash, event),
            previous_hash=previous_hash,
            verification_status=VerificationStatus.VALID,
            forwarded=False,
            timestamp_verified=utc_timestamp(),
        )
        chain.append(record)
        return record


def get_chain(session_id: str) -> list[GatewayChainRecord]:
    with _chains_lock:
        return [record.model_copy(deep=True) for record in _chains.get(session_id, [])]


def truncate_chain(
    session_id: str, rollback_to_turn_id: int
) -> ChainTruncationResult:
    if rollback_to_turn_id < -1:
        raise ValueError("rollback_to_turn_id must be -1 or a turn in the chain")

    with _chains_lock:
        chain = _chains.get(session_id, [])
        if rollback_to_turn_id == -1:
            retained_count = 0
            new_tip_hash = GENESIS_HASH
        else:
            matching_positions = [
                position
                for position, record in enumerate(chain)
                if record.turn_id == rollback_to_turn_id
            ]
            if not matching_positions:
                raise ValueError(
                    f"turn {rollback_to_turn_id} does not exist in session {session_id}"
                )
            retained_count = matching_positions[0] + 1
            retained_record = chain[retained_count - 1]
            if retained_record.verification_status != VerificationStatus.VALID:
                raise ValueError("rollback target must have VALID verification status")
            new_tip_hash = retained_record.computed_hash

        removed_turn_ids = [record.turn_id for record in chain[retained_count:]]
        _chains[session_id] = chain[:retained_count]
        return ChainTruncationResult(
            session_id=session_id,
            rollback_to_turn_id=rollback_to_turn_id,
            removed_turn_ids=removed_turn_ids,
            new_tip_hash=new_tip_hash,
        )
