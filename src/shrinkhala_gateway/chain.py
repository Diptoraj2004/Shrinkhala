import hashlib
import json
import threading
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from .integration_models import ChainTruncationResult, GatewayChainRecord, VerificationStatus

GENESIS = "GENESIS"
HASH_VERSION = 2
_HASHED_FIELDS = ("session_id", "turn_id", "agent_id", "recipient_agent_id", "raw_output", "timestamp")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _field(event: Any, name: str) -> Any:
    if isinstance(event, Mapping):
        if name not in event:
            raise KeyError(f"gateway event is missing required field {name!r}")
        return event[name]
    if not hasattr(event, name):
        raise AttributeError(f"gateway event is missing required field {name!r}")
    return getattr(event, name)


def _snapshot(event: Any) -> dict[str, Any]:
    return {name: _field(event, name) for name in _HASHED_FIELDS}


def compute_link_hash(previous_hash: str, event: Any) -> str:
    """Version-2 canonical JSON hash; includes both ends of the agent handoff."""
    payload = {"version": HASH_VERSION, "previous_hash": previous_hash, **_snapshot(event)}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class Gateway:
    """In-memory per-session chain with immutable provenance records."""

    def __init__(self) -> None:
        self._events: dict[str, list[dict[str, Any]]] = {}
        self._records: dict[str, list[GatewayChainRecord]] = {}
        self._lock = threading.RLock()

    def ingest_turn(self, event: Any) -> GatewayChainRecord:
        snapshot = _snapshot(event)
        session_id, turn_id = snapshot["session_id"], snapshot["turn_id"]
        with self._lock:
            records = self._records.setdefault(session_id, [])
            events = self._events.setdefault(session_id, [])
            previous_hash = records[-1].computed_hash if records else GENESIS
            expected_turn = records[-1].turn_id + 1 if records else 0
            verified = self._verify_locked(session_id)
            tip_intact = len(records) == len(events) and all(
                r.verification_status == VerificationStatus.VALID for r in verified
            )
            valid = isinstance(turn_id, int) and not isinstance(turn_id, bool) and turn_id == expected_turn and tip_intact
            record = GatewayChainRecord(
                session_id=session_id,
                turn_id=turn_id,
                agent_id=snapshot["agent_id"],
                recipient_agent_id=snapshot["recipient_agent_id"],
                chain_position=len(records),
                hash_version=HASH_VERSION,
                computed_hash=compute_link_hash(previous_hash, snapshot),
                previous_hash=previous_hash,
                verification_status=VerificationStatus.VALID if valid else VerificationStatus.INVALID,
                forwarded=valid,
                timestamp_verified=_now(),
            )
            if valid:
                records.append(record.model_copy(deep=True))
                events.append(dict(snapshot))
            return record.model_copy(deep=True)

    def get_chain(self, session_id: str) -> list[GatewayChainRecord]:
        with self._lock:
            return [record.model_copy(deep=True) for record in self._records.get(session_id, [])]

    def _verify_locked(self, session_id: str) -> list[GatewayChainRecord]:
        records = self._records.get(session_id, [])
        events = self._events.get(session_id, [])
        previous_hash = GENESIS
        broken = len(records) != len(events)
        checked: list[GatewayChainRecord] = []
        for position, record in enumerate(records):
            snapshot = events[position] if position < len(events) else None
            valid = (
                not broken
                and snapshot is not None
                and record.hash_version == HASH_VERSION
                and record.chain_position == position
                and record.previous_hash == previous_hash
                and record.session_id == session_id
                and record.turn_id == position
                and snapshot.get("session_id") == record.session_id
                and snapshot.get("turn_id") == record.turn_id
                and snapshot.get("agent_id") == record.agent_id
                and snapshot.get("recipient_agent_id") == record.recipient_agent_id
                and compute_link_hash(previous_hash, snapshot) == record.computed_hash
            )
            if not valid:
                broken = True
            checked.append(record.model_copy(update={
                "verification_status": VerificationStatus.VALID if not broken else VerificationStatus.INVALID,
                "forwarded": bool(not broken and record.forwarded),
            }))
            previous_hash = record.computed_hash
        return checked

    def verify_chain(self, session_id: str) -> list[GatewayChainRecord]:
        """Recompute every link and bind sender/recipient metadata to the hashed snapshot."""
        with self._lock:
            return self._verify_locked(session_id)

    def truncate_chain(self, session_id: str, rollback_to_turn_id: int) -> ChainTruncationResult:
        with self._lock:
            records = self._records.get(session_id)
            if not records:
                raise ValueError(f"unknown session {session_id}")
            verification = self._verify_locked(session_id)
            if len(verification) != len(records) or any(r.verification_status != VerificationStatus.VALID for r in verification):
                raise ValueError("cannot truncate a chain that fails integrity verification")
            keep = next((i for i, r in enumerate(records) if r.turn_id == rollback_to_turn_id), None)
            if keep is None:
                raise ValueError(f"turn {rollback_to_turn_id} is not in the chain")
            removed = [r.turn_id for r in records[keep + 1:]]
            self._records[session_id] = records[:keep + 1]
            self._events[session_id] = self._events[session_id][:keep + 1]
            return ChainTruncationResult(
                session_id=session_id,
                rollback_to_turn_id=rollback_to_turn_id,
                removed_turn_ids=removed,
                new_tip_hash=records[keep].computed_hash,
                timestamp=_now(),
            )


_default = Gateway()
ingest_turn = _default.ingest_turn
get_chain = _default.get_chain
verify_chain = _default.verify_chain
truncate_chain = _default.truncate_chain
