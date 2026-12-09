import pytest
from pad_monitor.ds4 import parse_report
from pad_monitor.state import Button, ControllerState


def make_bt_report(buttons: int = 0x08, status: int = 0x08) -> list[int]:
    report = [0] * 78
    report[0] = 0x11
    report[7] = buttons
    report[32] = status
    return report


def test_idle_controller_reports_battery_without_buttons():
    state = parse_report(make_bt_report())

    assert state == ControllerState(
        battery_level=8, is_charging=False, pressed=frozenset()
    )


def test_cable_connected_reports_charging_and_level():
    state = parse_report(make_bt_report(status=0x1B))

    assert state == ControllerState(
        battery_level=11, is_charging=True, pressed=frozenset()
    )


@pytest.mark.parametrize(
    ("buttons_byte", "expected"),
    [
        (0x28, {Button.CROSS}),
        (0x98, {Button.SQUARE, Button.TRIANGLE}),
        (0x18, {Button.SQUARE}),
        (0x48, {Button.CIRCLE}),
        (0x88, {Button.TRIANGLE}),
        (0xF8, {Button.SQUARE, Button.CROSS, Button.CIRCLE, Button.TRIANGLE}),
    ],
)
def test_face_buttons_are_reported_as_pressed(buttons_byte, expected):
    state = parse_report(make_bt_report(buttons=buttons_byte))

    assert state.pressed == frozenset(expected)
