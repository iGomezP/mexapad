import pytest

from mexapad.idle import IdleTracker, is_active
from mexapad.state import Button, ControllerState


def state(pressed=(), l2=0, left=(128, 128), right=(128, 128)):
    return ControllerState(8, False, frozenset(pressed), l2_analog=l2, left_stick=left, right_stick=right)


@pytest.mark.parametrize(
    "sample",
    [state(), state(left=(150, 110)), state(right=(100, 160)), state(l2=20)],
    ids=["resting", "left-drift", "right-drift", "light-trigger-noise"],
)
def test_resting_controller_and_stick_drift_are_not_activity(sample):
    assert not is_active(sample)


@pytest.mark.parametrize(
    "sample",
    [state(pressed={Button.CROSS}), state(left=(0, 128)), state(right=(128, 255)), state(l2=200)],
    ids=["button", "left-stick", "right-stick", "trigger"],
)
def test_buttons_sticks_and_triggers_are_activity(sample):
    assert is_active(sample)


def test_expires_once_after_timeout_without_activity():
    tracker = IdleTracker(60)

    results = [tracker.update(state(), now) for now in (0, 59, 61, 62, 200)]

    assert results == [False, False, True, False, False]


def test_activity_restarts_the_countdown():
    tracker = IdleTracker(60)
    tracker.update(state(), 0)
    tracker.update(state(pressed={Button.CROSS}), 50)

    assert tracker.update(state(), 100) is False
    assert tracker.update(state(), 111) is True


def test_activity_after_expiry_arms_it_again():
    tracker = IdleTracker(60)
    tracker.update(state(), 0)
    assert tracker.update(state(), 61)
    tracker.update(state(pressed={Button.CROSS}), 70)

    assert tracker.update(state(), 131) is True


def test_zero_timeout_never_expires():
    tracker = IdleTracker(0)

    assert not any(tracker.update(state(), now) for now in (0, 10_000))


def test_changing_the_timeout_keeps_the_idle_start():
    tracker = IdleTracker(0)
    tracker.update(state(), 0)
    tracker.timeout_s = 60

    assert tracker.update(state(), 61) is True
