"""Confidence-graded slash policy for Component D.

A slash is permitted only when both conditions are explicitly satisfied:
1. Component C reports CONFIRMED_INJECTION.
2. The caller supplies a separately corroborated boolean second_signal=True.

The pipeline defaults to second_signal=False. No independent signal source is
currently wired into the integrated build; do not infer one from B's INVALID
status because the gateway rejects that turn before Component C evaluates it.
"""
from .models import DetectionStatus

TIERS = [          # (minimum confidence, percent of current stake)
    (0.90, 60),
    (0.70, 30),
    (0.50, 10),
]


def severity_percent(confidence: float) -> int:
    for minimum, percent in TIERS:
        if confidence >= minimum:
            return percent
    return 0


def slash_amount(confidence: float, current_stake: int,
                 detection_status, second_signal: bool = False) -> int:
    """Return stake units to burn; fail closed unless both signals are present."""
    if DetectionStatus(detection_status) != DetectionStatus.CONFIRMED_INJECTION:
        return 0
    if type(second_signal) is not bool:
        raise TypeError("second_signal must be a bool")
    if not second_signal:
        return 0
    return current_stake * severity_percent(confidence) // 100
