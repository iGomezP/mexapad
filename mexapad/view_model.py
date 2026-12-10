"""Pure formatting helpers shared by the terminal and desktop views."""

from mexapad.state import Button, ChargeStatus, ControllerState

BATTERY_SCALE_MAX = 9
CABLE_SCALE_MAX = 11

BUTTON_SYMBOLS = {
    Button.SQUARE: "▢",
    Button.CROSS: "✕",
    Button.CIRCLE: "○",
    Button.TRIANGLE: "△",
    Button.DPAD_UP: "↑",
    Button.DPAD_RIGHT: "→",
    Button.DPAD_DOWN: "↓",
    Button.DPAD_LEFT: "←",
    Button.L1: "L1",
    Button.R1: "R1",
    Button.L2: "L2",
    Button.R2: "R2",
    Button.L3: "L3",
    Button.R3: "R3",
    Button.SHARE: "Share",
    Button.OPTIONS: "Options",
    Button.PS: "PS",
    Button.TOUCHPAD: "Touchpad",
}

CHARGE_LABELS = {
    ChargeStatus.ON_BATTERY: "On battery",
    ChargeStatus.CHARGING: "⚡ Charging",
    ChargeStatus.CHARGED: "⚡ Charged",
}


def battery_headline(state: ControllerState) -> str:
    return f"{state.battery_percent}%"


def level_caption(state: ControllerState) -> str:
    scale = CABLE_SCALE_MAX if state.is_charging else BATTERY_SCALE_MAX
    return f"Level {state.battery_level} of {scale}"


def charge_label(state: ControllerState) -> str:
    return CHARGE_LABELS[state.charge_status]


def charge_badge(state: ControllerState) -> tuple[str, bool]:
    """The badge word, and whether to draw the charging bolt next to it."""
    on_cable = state.charge_status is not ChargeStatus.ON_BATTERY
    return CHARGE_LABELS[state.charge_status].removeprefix("⚡ "), on_cable


def pressed_summary(state: ControllerState) -> str:
    symbols = [BUTTON_SYMBOLS[button] for button in BUTTON_SYMBOLS if button in state.pressed]
    return " ".join(symbols) or "-"


def hex_byte(value: int) -> str:
    return f"0x{value:02x}"


def color_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)
