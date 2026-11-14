"""
Our contribution: confidence -> slash amount.

The detector (Component C) gives a calibrated confidence between 0 and 1.
Instead of slashing a fixed amount for every violation (what 2509.09215 does),
we scale the penalty with how sure the detector is.

Simple tiers (easy to explain, easy to change later):
    confidence < 0.50          -> 0%   (too unsure, do not slash)
    0.50 <= confidence < 0.70  -> 10%
    0.70 <= confidence < 0.90  -> 30%
    confidence >= 0.90         -> 60%
The percentage is taken from the agent's CURRENT stake.

The PRD asks for two independent signals before slashing (false-positive
protection), so slashing also needs `hash_chain_broken` OR a second signal.
"""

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


def slash_amount(confidence: float, current_stake: int, second_signal: bool = True) -> int:
    """Return how many stake units to burn. 0 means 'do not slash'."""
    if not second_signal:      # only one signal agrees -> no irreversible penalty
        return 0
    return current_stake * severity_percent(confidence) // 100
