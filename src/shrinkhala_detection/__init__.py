"""Public Component C package entry point.

The contract's public decide_healing() returns a HealingDirective. Callers that
need the verified retained chain should use the explicitly named
decide_healing_with_pruned_chain() helper.
"""
from .component_c import (
    DetectionStatus,
    HealingDirective,
    InjectionDetectionResult,
    MissingChainFieldError,
    SafetyViolation,
    decide_healing,
    decide_healing_with_pruned_chain,
    detect,
)

__all__ = [
    "DetectionStatus",
    "HealingDirective",
    "InjectionDetectionResult",
    "MissingChainFieldError",
    "SafetyViolation",
    "decide_healing",
    "decide_healing_with_pruned_chain",
    "detect",
]
