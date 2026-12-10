"""Pure formatting helpers shared by the terminal and desktop views."""

import math
from dataclasses import dataclass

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


# Update notice animation (Penpot "Update notice · animation spec"): fade in,
# three glow pulses, then rest with a slow breathing dot.
NOTICE_FADE_MS = 300
NOTICE_PULSE_MS = 1200
NOTICE_PULSES = 3
NOTICE_PULSE_PEAK = 0.35
NOTICE_REST_GLOW = 0.12
NOTICE_BREATHE_MS = 2000
NOTICE_REST_MS = NOTICE_FADE_MS + NOTICE_PULSE_MS * NOTICE_PULSES


@dataclass(frozen=True)
class NoticeFrame:
    fade: float  # 0..1: how far the pill has faded in
    glow: float  # opacity of the halo around the pill
    dot: float  # opacity of the dot before the text


def notice_frame(elapsed_ms: float) -> NoticeFrame:
    """How the update notice looks `elapsed_ms` after it appears."""
    if elapsed_ms < NOTICE_FADE_MS:
        return NoticeFrame(max(elapsed_ms, 0) / NOTICE_FADE_MS, NOTICE_REST_GLOW, 1.0)
    if elapsed_ms < NOTICE_REST_MS:
        phase = (elapsed_ms - NOTICE_FADE_MS) % NOTICE_PULSE_MS / NOTICE_PULSE_MS
        glow = NOTICE_REST_GLOW + (NOTICE_PULSE_PEAK - NOTICE_REST_GLOW) * math.sin(math.pi * phase)
        return NoticeFrame(1.0, glow, 1.0)
    breath = math.cos(2 * math.pi * (elapsed_ms - NOTICE_REST_MS) / NOTICE_BREATHE_MS)
    return NoticeFrame(1.0, NOTICE_REST_GLOW, 0.8 + 0.2 * breath)
