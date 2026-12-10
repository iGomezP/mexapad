import pytest

from mexapad.ds4 import UnsupportedReportError, parse_report
from mexapad.state import Button, ControllerState

STICK_CENTER = 0x80  # real idle reports carry centered sticks, not zeros


def make_bt_report(buttons: int = 0x08, status: int = 0x08) -> list[int]:
    report = [0] * 78
    report[0] = 0x11
    report[3:7] = [STICK_CENTER] * 4
    report[7] = buttons
    report[32] = status
    return report


def make_usb_report(buttons: int = 0x08, status: int = 0x08) -> list[int]:
    report = [0] * 64
    report[0] = 0x01
    report[1:5] = [STICK_CENTER] * 4
    report[5] = buttons
    report[30] = status
    return report


def make_report(transport: str, **usb_bytes: int) -> list[int]:
    """Build a report from USB-relative byte positions, shifted for Bluetooth."""
    report = make_usb_report() if transport == "usb" else make_bt_report()
    offset = 0 if transport == "usb" else 2
    for name, value in usb_bytes.items():
        report[int(name.removeprefix("b")) + offset] = value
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


def test_usb_report_uses_usb_offsets():
    state = parse_report(make_usb_report(buttons=0x28, status=0x1B))

    assert state == ControllerState(
        battery_level=11, is_charging=True, pressed=frozenset({Button.CROSS})
    )


def test_unknown_report_id_raises_clear_error():
    report = make_bt_report()
    report[0] = 0x05

    with pytest.raises(UnsupportedReportError, match="Unsupported DS4 report id: 0x05"):
        parse_report(report)


def test_short_bluetooth_basic_report_raises_clear_error():
    basic_mode_report = [0x01, 0x80, 0x80, 0x80, 0x80, 0x08, 0x00, 0x00, 0x00, 0x00]

    with pytest.raises(UnsupportedReportError, match="too short"):
        parse_report(basic_mode_report)


@pytest.mark.parametrize("transport", ["usb", "bt"])
@pytest.mark.parametrize(
    ("dpad", "expected"),
    [
        (0x0, {Button.DPAD_UP}),
        (0x1, {Button.DPAD_UP, Button.DPAD_RIGHT}),
        (0x2, {Button.DPAD_RIGHT}),
        (0x3, {Button.DPAD_RIGHT, Button.DPAD_DOWN}),
        (0x4, {Button.DPAD_DOWN}),
        (0x5, {Button.DPAD_DOWN, Button.DPAD_LEFT}),
        (0x6, {Button.DPAD_LEFT}),
        (0x7, {Button.DPAD_LEFT, Button.DPAD_UP}),
        (0x8, set()),
    ],
)
def test_dpad_directions_including_diagonals(transport, dpad, expected):
    state = parse_report(make_report(transport, b5=dpad))

    assert state.pressed == frozenset(expected)


@pytest.mark.parametrize("transport", ["usb", "bt"])
@pytest.mark.parametrize(
    ("byte6", "expected"),
    [
        (0x01, Button.L1),
        (0x02, Button.R1),
        (0x04, Button.L2),
        (0x08, Button.R2),
        (0x10, Button.SHARE),
        (0x20, Button.OPTIONS),
        (0x40, Button.L3),
        (0x80, Button.R3),
    ],
)
def test_shoulder_and_menu_buttons(transport, byte6, expected):
    state = parse_report(make_report(transport, b6=byte6))

    assert state.pressed == frozenset({expected})


@pytest.mark.parametrize("transport", ["usb", "bt"])
@pytest.mark.parametrize(
    ("byte7", "expected"),
    [
        (0x01, {Button.PS}),
        (0x02, {Button.TOUCHPAD}),
        (0xFC, set()),
    ],
)
def test_ps_and_touchpad_ignore_report_counter(transport, byte7, expected):
    state = parse_report(make_report(transport, b7=byte7))

    assert state.pressed == frozenset(expected)


@pytest.mark.parametrize("transport", ["usb", "bt"])
def test_analog_triggers_are_reported(transport):
    state = parse_report(make_report(transport, b8=0x40, b9=0xFF))

    assert (state.l2_analog, state.r2_analog) == (0x40, 0xFF)


@pytest.mark.parametrize("transport", ["usb", "bt"])
def test_sticks_are_reported_as_x_y_pairs(transport):
    state = parse_report(make_report(transport, b1=0x00, b2=0xFF, b3=0x80, b4=0x7F))

    assert state.left_stick == (0x00, 0xFF)
    assert state.right_stick == (0x80, 0x7F)


def test_sticks_default_to_center_in_model():
    state = ControllerState(battery_level=8, is_charging=False, pressed=frozenset())

    assert state.left_stick == state.right_stick == (128, 128)
