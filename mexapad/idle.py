"""Decide when a controller has been left alone long enough to power off."""

from mexapad.state import STICK_CENTER, ControllerState

# Worn sticks rest off-center and triggers jitter a little: ignore that noise.
STICK_DEADZONE = 40
TRIGGER_DEADZONE = 30


def is_active(state: ControllerState) -> bool:
    if state.pressed:
        return True
    if max(state.l2_analog, state.r2_analog) > TRIGGER_DEADZONE:
        return True
    return any(
        abs(axis - center) > STICK_DEADZONE
        for stick in (state.left_stick, state.right_stick)
        for axis, center in zip(stick, STICK_CENTER)
    )


class IdleTracker:
    """update() returns True once when the timeout passes without activity.
    A timeout of 0 turns it off."""

    def __init__(self, timeout_s: float) -> None:
        self.timeout_s = timeout_s
        self._idle_since: float | None = None
        self._fired = False

    def update(self, state: ControllerState, now: float) -> bool:
        if is_active(state) or self._idle_since is None:
            self._idle_since = now
            self._fired = False
            return False
        if self._fired or self.timeout_s <= 0:
            return False
        if now - self._idle_since >= self.timeout_s:
            self._fired = True
            return True
        return False
