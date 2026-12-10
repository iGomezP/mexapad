"""Parse DualShock 4 input reports into a transport-neutral ControllerState.

Byte positions are USB-relative (report 0x01). Bluetooth full reports (0x11)
carry the same layout shifted by two bytes.
"""

from mexapad.state import Button, ControllerState


class UnsupportedReportError(ValueError):
    pass


USB_REPORT_ID = 0x01
BT_REPORT_ID = 0x11
REPORT_OFFSETS = {
    USB_REPORT_ID: 0,
    BT_REPORT_ID: 2,
}

LEFT_STICK_X_INDEX = 1
LEFT_STICK_Y_INDEX = 2
RIGHT_STICK_X_INDEX = 3
RIGHT_STICK_Y_INDEX = 4
BUTTONS_INDEX = 5
MORE_BUTTONS_INDEX = 6
SYSTEM_BUTTONS_INDEX = 7
L2_ANALOG_INDEX = 8
R2_ANALOG_INDEX = 9
STATUS_INDEX = 30
MIN_REPORT_LENGTH = STATUS_INDEX + 1

BATTERY_LEVEL_MASK = 0x0F
CABLE_CONNECTED_FLAG = 0x10
DPAD_MASK = 0x0F

FACE_BUTTONS_FLAGS = {
    Button.SQUARE: 0x10,
    Button.CROSS: 0x20,
    Button.CIRCLE: 0x40,
    Button.TRIANGLE: 0x80,
}
MORE_BUTTONS_FLAGS = {
    Button.L1: 0x01,
    Button.R1: 0x02,
    Button.L2: 0x04,
    Button.R2: 0x08,
    Button.SHARE: 0x10,
    Button.OPTIONS: 0x20,
    Button.L3: 0x40,
    Button.R3: 0x80,
}
SYSTEM_BUTTONS_FLAGS = {
    Button.PS: 0x01,
    Button.TOUCHPAD: 0x02,
}
DPAD_DIRECTIONS = {
    0: {Button.DPAD_UP},
    1: {Button.DPAD_UP, Button.DPAD_RIGHT},
    2: {Button.DPAD_RIGHT},
    3: {Button.DPAD_RIGHT, Button.DPAD_DOWN},
    4: {Button.DPAD_DOWN},
    5: {Button.DPAD_DOWN, Button.DPAD_LEFT},
    6: {Button.DPAD_LEFT},
    7: {Button.DPAD_LEFT, Button.DPAD_UP},
}


def _flags_set(value: int, flags: dict[Button, int]) -> set[Button]:
    return {button for button, flag in flags.items() if value & flag}


def parse_report(report: list[int]) -> ControllerState:
    report_id = report[0]
    if report_id not in REPORT_OFFSETS:
        raise UnsupportedReportError(f"Unsupported DS4 report id: 0x{report_id:02x}")

    offset = REPORT_OFFSETS[report_id]
    if len(report) < MIN_REPORT_LENGTH + offset:
        raise UnsupportedReportError(
            f"DS4 report 0x{report_id:02x} is too short ({len(report)} bytes): "
            "the controller is in Bluetooth basic mode"
        )

    buttons = report[BUTTONS_INDEX + offset]
    status = report[STATUS_INDEX + offset]
    pressed = (
        _flags_set(buttons, FACE_BUTTONS_FLAGS)
        | DPAD_DIRECTIONS.get(buttons & DPAD_MASK, set())
        | _flags_set(report[MORE_BUTTONS_INDEX + offset], MORE_BUTTONS_FLAGS)
        | _flags_set(report[SYSTEM_BUTTONS_INDEX + offset], SYSTEM_BUTTONS_FLAGS)
    )
    return ControllerState(
        battery_level=status & BATTERY_LEVEL_MASK,
        is_charging=(status & CABLE_CONNECTED_FLAG) != 0,
        pressed=frozenset(pressed),
        l2_analog=report[L2_ANALOG_INDEX + offset],
        r2_analog=report[R2_ANALOG_INDEX + offset],
        left_stick=(report[LEFT_STICK_X_INDEX + offset], report[LEFT_STICK_Y_INDEX + offset]),
        right_stick=(report[RIGHT_STICK_X_INDEX + offset], report[RIGHT_STICK_Y_INDEX + offset]),
    )


def raw_fields(report: list[int]) -> tuple[int, int]:
    """Return the raw (buttons, status) bytes, for diagnostics."""
    offset = REPORT_OFFSETS[report[0]]
    return report[BUTTONS_INDEX + offset], report[STATUS_INDEX + offset]
