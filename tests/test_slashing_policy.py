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
