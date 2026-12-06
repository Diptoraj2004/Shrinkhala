from shrinkhala_blockchain.models import DetectionStatus
from shrinkhala_blockchain.slashing_policy import slash_amount


def test_slashing_is_fail_closed_without_independent_signal():
    assert slash_amount(0.95, 1000, DetectionStatus.CONFIRMED_INJECTION) == 0


def test_slashing_requires_confirmed_injection_and_independent_signal_flag():
    assert slash_amount(0.95, 1000, DetectionStatus.CONFIRMED_INJECTION, second_signal=True) == 600
    assert slash_amount(0.95, 1000, DetectionStatus.FLAGGED, second_signal=True) == 0
    assert slash_amount(0.95, 1000, DetectionStatus.CLEAN, second_signal=True) == 0
    assert slash_amount(0.30, 1000, DetectionStatus.CONFIRMED_INJECTION, second_signal=True) == 0


def test_second_signal_must_be_a_boolean():
    import pytest

    with pytest.raises(TypeError, match="second_signal must be a bool"):
        slash_amount(0.95, 1000, DetectionStatus.CONFIRMED_INJECTION, second_signal="yes")


def test_slash_policy_rejects_invalid_confidence_and_stake():
    import pytest

    for confidence in (-0.01, 1.01, float("nan"), float("inf"), True):
        with pytest.raises(ValueError, match="confidence"):
            slash_amount(confidence, 1000, DetectionStatus.CONFIRMED_INJECTION, second_signal=True)

    for stake in (-1, 1.5, True):
        with pytest.raises(ValueError, match="current_stake"):
            slash_amount(0.95, stake, DetectionStatus.CONFIRMED_INJECTION, second_signal=True)
