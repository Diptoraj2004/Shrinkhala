"""
Our contribution: confidence -> slash amount.

The detector (Component C) gives a calibrated confidence between 0 and 1.
Instead of slashing a fixed amount for every violation (what 2509.09215 does),
we scale the penalty with how sure the detector is.

Tiers (easy to explain, easy to change later):
    confidence < 0.50          -> 0%   (too unsure, do not slash)
    0.50 <= confidence < 0.70  -> 10%
    0.70 <= confidence < 0.90  -> 30%
    confidence >= 0.90         -> 60%
The percentage is taken from the agent's CURRENT stake.

We slash ONLY when BOTH of these are true (false-positive protection, PRD Section 6):
    1. detection_status == CONFIRMED_INJECTION   (from Component C)
    2. a second, independent signal agrees        (default: NOT agreed -> no slash)

PROPOSED second signal (to be agreed with Lisa / owner of B): Component B marks
the chain INVALID. Use second_signal_from_chain() for that.
"""
from .models import DetectionStatus, VerificationStatus

TIERS = [          # (minimum confidence, percent of stake)
    (0.90, 60),
    (0.70, 30),
    (0.50, 10),
]


def severity_percent(confidence: float) -> int:
    for minimum, percent in TIERS:
        if confidence >= minimum:
            return percent
    return 0


def second_signal_from_chain(verification_status) -> bool:
    """PROPOSED: the second signal is 'B marked the chain INVALID'."""
    return VerificationStatus(verification_status) == VerificationStatus.INVALID


def slash_amount(confidence: float, current_stake: int,
                 detection_status, second_signal: bool = False) -> int:
    """Return how many stake units to burn. 0 means 'do not slash'."""
    if DetectionStatus(detection_status) != DetectionStatus.CONFIRMED_INJECTION:
        return 0                      # CLEAN / FLAGGED never slash
    if not second_signal:
        return 0                      # one signal alone is not enough
    return current_stake * severity_percent(confidence) // 100
