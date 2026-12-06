"""Component C package entry point.

The contract (Section 3) says decide_healing returns the HealingDirective. component_c.decide_healing
returns (directive, pruned_chain), so this wrapper returns only the directive. It can be removed
once component_c.decide_healing is changed to match the contract.
"""
from . import component_c as _c
from .component_c import (
    DetectionStatus,
    HealingDirective,
    InjectionDetectionResult,
    MissingChainFieldError,
    SafetyViolation,
    detect,
)


def decide_healing(session_id: str, triggering_turn_id: int, chain: list) -> HealingDirective:
    directive, _pruned_chain = _c.decide_healing(session_id, triggering_turn_id, chain)
    return directive


__all__ = [
    "DetectionStatus",
    "HealingDirective",
    "InjectionDetectionResult",
    "MissingChainFieldError",
    "SafetyViolation",
    "decide_healing",
    "detect",
]
