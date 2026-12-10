from mexapad.state import Button, ControllerState

BATTERY_LEVEL_MASK = 0x0F
CABLE_CONNECTED_FLAG = 0x10
FACE_BUTTONS_FLAGS = {
    Button.SQUARE: 0x10,
    Button.CROSS: 0x20,
    Button.CIRCLE: 0x40,
    Button.TRIANGLE: 0x80,
}

USB_REPORT_ID = 0x01
BT_REPORT_ID = 0x11
BUTTONS_INDEX = 5
STATUS_INDEX = 30
REPORT_OFFSETS = {
    USB_REPORT_ID: 0,
    BT_REPORT_ID: 2,
}

def parse_report(report: list[int]) -> ControllerState:
    offset = REPORT_OFFSETS[report[0]]
    status = report[STATUS_INDEX + offset]
    buttons = report[BUTTONS_INDEX + offset]
    pressed = frozenset(
        button for button, flag in FACE_BUTTONS_FLAGS.items() if buttons & flag
    )
    return ControllerState(
        battery_level=status & BATTERY_LEVEL_MASK,
        is_charging=(status & CABLE_CONNECTED_FLAG) != 0,
        pressed=pressed,
    )