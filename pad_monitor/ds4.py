from pad_monitor.state import Button, ControllerState

BT_STATUS_INDEX = 32
BATTERY_LEVEL_MASK = 0x0F
CABLE_CONNECTED_FLAG = 0x10
BT_BUTTONS_INDEX = 7
FACE_BUTTONS_FLAGS = {
    Button.SQUARE: 0x10,
    Button.CROSS: 0x20,
    Button.CIRCLE: 0x40,
    Button.TRIANGLE: 0x80,
}


def parse_report(report: list[int]) -> ControllerState:
    status = report[BT_STATUS_INDEX]
    buttons = report[BT_BUTTONS_INDEX]
    pressed = frozenset(
        button for button, flag in FACE_BUTTONS_FLAGS.items() if buttons & flag
    )
    return ControllerState(
        battery_level=status & BATTERY_LEVEL_MASK,
        is_charging=(status & CABLE_CONNECTED_FLAG) != 0,
        pressed=pressed,
    )
