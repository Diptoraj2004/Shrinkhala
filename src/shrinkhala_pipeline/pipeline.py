"""The gateway A calls: connects B, C, D and E in the order set by contract Section 6."""
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Callable

from shrinkhala_audit import attest_agent_card

CONFIRMED = "CONFIRMED_INJECTION"
VALID = "VALID"


def _value(item: Any) -> Any:
    return getattr(item, "value", item)


def _get(obj: Any, name: str) -> Any:
    # Mapping results must satisfy the same required-field contract as the Pydantic model.
    return obj[name] if isinstance(obj, Mapping) else getattr(obj, name)


def _with_session(record: Any, session_id: str, turn_id: int) -> Any:
    """D's slash and reauthorize events belong to an agent, not a session. Attach the session so the timeline shows them."""
    missing = {"session_id": session_id, "related_turn_id": turn_id}
    if isinstance(record, Mapping):
        return {**record, **{k: v for k, v in missing.items() if record.get(k) is None}}
    return record.model_copy(update={k: v for k, v in missing.items() if getattr(record, k) is None})


@dataclass
class _Heal:
    directive: Any
    agent_address: str
    slashed: bool


class Pipeline:
    """Components are passed in, so each can be the real one or a stand-in.

    gateway         B: ingest_turn, get_chain, truncate_chain
    detect          C: detect(raw_output, session_id, turn_id)
    decide_healing  C: decide_healing(session_id, turn_id, chain)
    registry        {agent_id: AgentRegistryEntry}, see registry.load_registry
    audit           E: log(item). Defaults to shrinkhala_audit.log
    chain           D client, or None to run without the blockchain
    slash_amount    D: slash_amount(confidence, stake, detection_status, second_signal=...)
    """

    def __init__(
        self,
        *,
        gateway: Any,
        detect: Callable[..., Any],
        decide_healing: Callable[..., Any],
        registry: Mapping[str, Any],
        audit: Callable[[Any], None] | None = None,
        chain: Any = None,
        slash_amount: Callable[..., int] | None = None,
        independent_signal_provider: Callable[..., bool] | None = None,
        max_heals: int = 3,
    ) -> None:
        if chain is not None and slash_amount is None:
            raise ValueError("slash_amount is required when a chain client is given")
        if audit is None:
            from shrinkhala_audit import log as audit
        self.gateway = gateway
        self.detect = detect
        self.decide_healing = decide_healing
        self.registry = registry
        self.audit = audit
        self.chain = chain
        self.slash_amount = slash_amount
        self.independent_signal_provider = independent_signal_provider
        self.max_heals = max_heals
        self._pending: dict[str, list[_Heal]] = {}

    def register_agents(self) -> list[Any]:
        """Attest every agent card (E) and register its hash on the chain (D)."""
        attestations = []
        for entry in self.registry.values():
            attestation = attest_agent_card(entry.agent_id, entry.card, entry.agent_address)
            attestations.append(attestation)
            if self.chain is not None:
                try:
                    self.audit(self.chain.register_agent(attestation.agent_card_hash, entry.agent_address))
                except Exception as error:  # duplicate registration is safe only for the same card
                    if "already registered" not in str(error).lower():
                        raise
                    read_hash = getattr(self.chain, "get_agent_card_hash", None)
                    if not callable(read_hash):
                        raise RuntimeError(
                            "agent address is already registered, but the chain client cannot verify its Agent Card hash"
                        ) from error
                    existing_hash = read_hash(entry.agent_address)
                    if not isinstance(existing_hash, str) or existing_hash.lower() != attestation.agent_card_hash.lower():
                        raise RuntimeError(
                            f"agent address {entry.agent_address} is registered with a different Agent Card hash"
                        ) from error
        return attestations

    def ingest_turn(self, event: Any) -> Any:
        """Called by A after every turn. The returned record has forwarded=False when A must stop."""
        session_id, turn_id = _get(event, "session_id"), _get(event, "turn_id")
        record = self.gateway.ingest_turn(event)
        self.audit(event)
        self.audit(record)
        if _value(record.verification_status) != VALID:
            return record  # B refused the turn; it is already marked forwarded=False

        detection = self.detect(_get(event, "raw_output"), session_id, turn_id)
        self.audit(detection)
        if _value(detection.detection_status) != CONFIRMED:
            if self.chain is not None:
                self.audit(self.chain.commit_checkpoint(session_id, turn_id, record.computed_hash))
            return record

        agent_id = _get(event, "agent_id")
        if agent_id not in self.registry:  # fail before any state changes
            raise KeyError(f"agent {agent_id} is not in the agent registry")
        address = self.registry[agent_id].agent_address

        directive = self.decide_healing(session_id, turn_id, self.gateway.get_chain(session_id))
        rollback_to_turn_id = _get(directive, "rollback_to_turn_id")
        if (
            not isinstance(rollback_to_turn_id, int)
            or isinstance(rollback_to_turn_id, bool)
            or rollback_to_turn_id < 0
            or rollback_to_turn_id >= turn_id
        ):
            # In particular, Component C currently falls back to 0 when turn 0
            # itself is the first confirmed injection. That is not a clean
            # checkpoint. Do not keep it, resume from it, or pass it to D.
            raise ValueError(
                "unsafe healing directive: rollback_to_turn_id must identify "
                "a clean turn strictly before the triggering turn; this session "
                "has no supported preceding clean checkpoint"
            )
        # Obtain and validate the independent signal and policy result before
        # mutating either the in-memory chain (B) or the EVM state (D).
        second_signal = False
        amount = 0
        if self.chain is not None:
            if self.independent_signal_provider is not None:
                second_signal = self.independent_signal_provider(detection, record, event)
                if type(second_signal) is not bool:
                    raise TypeError("independent_signal_provider must return bool")
            amount = self.slash_amount(
                detection.confidence,
                self.chain.get_stake(address),
                detection.detection_status,
                second_signal=second_signal,
            )
            if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
                raise ValueError("slash_amount must return a non-negative integer")

        truncation = self.gateway.truncate_chain(session_id, rollback_to_turn_id)
        self.audit(directive)
        self.audit(truncation)

        slashed = False
        if self.chain is not None:
            self.audit(
                self.chain.report_compromise(
                    session_id, turn_id, directive.rollback_to_turn_id, directive.reason, address
                )
            )
            if amount > 0:
                self.audit(_with_session(
                    self.chain.slash(address, amount, directive.reason), session_id, turn_id
                ))
                slashed = True
        self._pending.setdefault(session_id, []).append(_Heal(directive, address, slashed))
        return record.model_copy(update={"forwarded": False})

    def run_session(self, swarm: Any, task: str, context: dict | None = None) -> Any:
        """Run A, and every time it halts on a confirmed injection, resume it from the rollback point."""
        result = swarm.run(task, context)
        heals = 0
        while _get(result, "halted_at_turn") is not None:
            session_id = _get(result, "session_id")
            heals += 1
            if heals > self.max_heals:
                raise RuntimeError(f"session {session_id} still halting after {self.max_heals} heals")
            if not self._pending.get(session_id):
                raise RuntimeError(f"session {session_id} halted without a healing directive")
            directive = self._pending[session_id][-1].directive
            kept = [e for e in _get(result, "events") if _get(e, "turn_id") <= directive.rollback_to_turn_id]
            result = swarm.resume(
                session_id, directive.rollback_to_turn_id, directive.continuation_directive, kept
            )
        self._finish_heals(_get(result, "session_id"))
        return result

    def _finish_heals(self, session_id: str) -> None:
        """Once a resumed run is healthy, re-authorize each slashed agent at its rollback checkpoint."""
        pending = self._pending.get(session_id, [])
        for heal in pending:
            if not (heal.slashed and self.chain is not None):
                continue
            if heal.directive.rollback_to_turn_id == -1:
                # No clean turn was retained. Use the all-zero bytes32 genesis marker.
                checkpoint_hash = "0" * 64
            else:
                checkpoint = next(
                    r for r in self.gateway.get_chain(session_id)
                    if r.turn_id == heal.directive.rollback_to_turn_id
                )
                checkpoint_hash = checkpoint.computed_hash
            record = self.chain.reauthorize(heal.agent_address, checkpoint_hash)
            self.audit(_with_session(record, session_id, heal.directive.rollback_to_turn_id))
        # Keep recovery information until every required re-authorization succeeds.
        self._pending.pop(session_id, None)
