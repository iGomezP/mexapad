import pytest

from mexapad.state import ChargeStatus, ControllerState


def make_state(battery_level: int, is_charging: bool) -> ControllerState:
    return ControllerState(
        battery_level=battery_level, is_charging=is_charging, pressed=frozenset()
    )


@pytest.mark.parametrize(
    ("level", "cable", "percent"),
    [
        (0, False, 10),
        (8, False, 90),
        (9, False, 100),
        (12, False, 100),
        (0, True, 0),
        (5, True, 50),
        (10, True, 100),
        (11, True, 100),
    ],
)
def test_battery_percent_follows_cable_scale(level, cable, percent):
    assert make_state(level, cable).battery_percent == percent


@pytest.mark.parametrize(
    ("level", "cable", "status"),
    [
        (8, False, ChargeStatus.ON_BATTERY),
        (5, True, ChargeStatus.CHARGING),
        (10, True, ChargeStatus.CHARGING),
        (11, True, ChargeStatus.CHARGED),
    ],
)
def test_charge_status(level, cable, status):
    assert make_state(level, cable).charge_status is status


def test_charging_below_full_stops_at_level_10_on_cable():
    def on_cable(level):
        return ControllerState(battery_level=level, is_charging=True, pressed=frozenset())

    assert on_cable(9).charging_below_full
    assert not on_cable(10).charging_below_full  # reads 100%, still "charging"
    assert not on_cable(11).charging_below_full
    assert not ControllerState(battery_level=3, is_charging=False, pressed=frozenset()).charging_below_full
