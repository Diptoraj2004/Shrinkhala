"""Confidence-graded slash policy for Component D.

A slash is permitted only when both conditions are explicitly satisfied:
1. Component C reports CONFIRMED_INJECTION.
2. The caller supplies a separately corroborated boolean second_signal=True.

The pipeline defaults to second_signal=False. No independent signal source is
currently wired into the integrated build; do not infer one from B's INVALID
status because the gateway rejects that turn before Component C evaluates it.
"""
import math

from .models import DetectionStatus

TIERS = [
    (0.90, 60),
    (0.70, 30),
    (0.50, 10),
]


def _validate_confidence(confidence: float) -> float:
    if (
        not isinstance(confidence, (int, float))
        or isinstance(confidence, bool)
        or not math.isfinite(confidence)
        or not 0.0 <= confidence <= 1.0
    ):
        raise ValueError("confidence must be a finite number in [0, 1]")
    return float(confidence)


def severity_percent(confidence: float) -> int:
    confidence = _validate_confidence(confidence)
    for minimum, percent in TIERS:
        if confidence >= minimum:
            return percent
    return 0


def slash_amount(
    confidence: float,
    current_stake: int,
    detection_status,
    second_signal: bool = False,
) -> int:
    """Return stake units to burn; fail closed unless both signals are present."""
    confidence = _validate_confidence(confidence)
    if (
        not isinstance(current_stake, int)
        or isinstance(current_stake, bool)
        or current_stake < 0
    ):
        raise ValueError("current_stake must be a non-negative integer")
    if type(second_signal) is not bool:
        raise TypeError("second_signal must be a bool")
    if DetectionStatus(detection_status) != DetectionStatus.CONFIRMED_INJECTION:
        return 0
    if not second_signal:
        return 0
    return current_stake * severity_percent(confidence) // 100
