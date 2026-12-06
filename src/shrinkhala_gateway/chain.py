import hashlib
import threading
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from .integration_models import ChainTruncationResult, GatewayChainRecord, VerificationStatus

GENESIS = "GENESIS"
_HASHED_FIELDS = ("session_id", "turn_id", "agent_id", "raw_output", "timestamp")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _field(event: Any, name: str) -> Any:
    return event[name] if isinstance(event, Mapping) else getattr(event, name)


def compute_link_hash(previous_hash: str, event: Any) -> str:
    """SHA-256 over previous_hash|session_id|turn_id|agent_id|raw_output|timestamp (contract Section 2)."""
    payload = "|".join(
        [previous_hash, *(str(_field(event, name)) for name in _HASHED_FIELDS)]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Gateway:
    """In-memory hash chain, one chain per session.

    Each turn is stored as a snapshot of the fields the hash covers, so a later
    change to the caller's event object cannot silently alter the chain.
    verify_chain recomputes every link from those snapshots. A turn that does not
    chain correctly is returned as INVALID with forwarded=False and is never stored.
    """

    def __init__(self) -> None:
        self._events: dict[str, list[dict[str, Any]]] = {}
        self._records: dict[str, list[GatewayChainRecord]] = {}
        self._lock = threading.Lock()

    def ingest_turn(self, event: Any) -> GatewayChainRecord:
        session_id = _field(event, "session_id")
        turn_id = _field(event, "turn_id")
        with self._lock:
            records = self._records.setdefault(session_id, [])
            events = self._events.setdefault(session_id, [])
            previous_hash = records[-1].computed_hash if records else GENESIS
            expected_turn = records[-1].turn_id + 1 if records else 0
            tip_intact = not records or (
                compute_link_hash(records[-1].previous_hash, events[-1])
                == records[-1].computed_hash
            )
            valid = turn_id == expected_turn and tip_intact
            record = GatewayChainRecord(
                session_id=session_id,
                turn_id=turn_id,
                agent_id=_field(event, "agent_id"),
                recipient_agent_id=_field(event, "recipient_agent_id"),
                chain_position=len(records),
                computed_hash=compute_link_hash(previous_hash, event),
                previous_hash=previous_hash,
                verification_status=VerificationStatus.VALID if valid else VerificationStatus.INVALID,
                forwarded=valid,
                timestamp_verified=_now(),
            )
            if valid:
                records.append(record)
                events.append({name: _field(event, name) for name in _HASHED_FIELDS})
            return record

    def get_chain(self, session_id: str) -> list[GatewayChainRecord]:
        with self._lock:
            return [record.model_copy(deep=True) for record in self._records.get(session_id, [])]

    def verify_chain(self, session_id: str) -> list[GatewayChainRecord]:
        """Recompute every link. Everything from the first broken link onward is INVALID."""
        with self._lock:
            records = self._records.get(session_id, [])
            events = self._events.get(session_id, [])
            previous_hash, broken, checked = GENESIS, False, []
            for record, snapshot in zip(records, events):
                if (
                    record.previous_hash != previous_hash
                    or compute_link_hash(previous_hash, snapshot) != record.computed_hash
                ):
                    broken = True
                status = VerificationStatus.INVALID if broken else VerificationStatus.VALID
                checked.append(record.model_copy(update={"verification_status": status}))
                previous_hash = record.computed_hash
            return checked

    def truncate_chain(self, session_id: str, rollback_to_turn_id: int) -> ChainTruncationResult:
        with self._lock:
            records = self._records.get(session_id)
            if not records:
                raise ValueError(f"unknown session {session_id}")
            keep = next(
                (i for i, r in enumerate(records) if r.turn_id == rollback_to_turn_id), None
            )
            if keep is None:
                raise ValueError(f"turn {rollback_to_turn_id} is not in the chain")
            removed = [r.turn_id for r in records[keep + 1 :]]
            self._records[session_id] = records[: keep + 1]
            self._events[session_id] = self._events[session_id][: keep + 1]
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
