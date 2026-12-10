"""Desktop window that mirrors the Penpot board "MexaPad · Main window"."""

import ctypes
import functools
import logging
import sys
import queue
import time
import tkinter as tk
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import font as tkfont

from mexapad import __version__
from mexapad.battery_alerts import FullChargeWatch, LowBatteryWatch, show_toast
from mexapad.updates import Release, UpdateFound, start_update_check
from mexapad.colors import MIN_DISTANCE, color_distance
from mexapad.discovery import DiscoveredController, Generation
from mexapad.lightbar import Rgb, apply_brightness
from mexapad.manager import ControllerManager
from mexapad.resources import APP_USER_MODEL_ID, ICON_PNG
from mexapad.settings import LOW_BATTERY_CHOICES
from mexapad.state import STICK_CENTER, Button, ChargeStatus, ControllerState
from mexapad.view_model import (
    BUTTON_SYMBOLS,
    battery_headline,
    charge_badge,
    color_hex,
    hex_byte,
    level_caption,
    notice_frame,
    NOTICE_REST_MS,
    pressed_summary,
)
from mexapad.worker import (
    ColorApplied,
    ControllerFound,
    ControllerLost,
    StateUpdated,
    IdleExpired,
    WorkerError,
)

log = logging.getLogger(__name__)

SIDEBAR_WIDTH = 220
WIDTH, HEIGHT = 1040, 780
POLL_MS = 30
SCAN_MS = 1500
IDLE_CHOICES = [0, 5, 10, 15, 30, 60]  # minutes; 0 = never
SIGNATURE_URL = "https://zevaken.com/en/"

BG = "#0F1117"
SIDEBAR_BG = "#0B0D12"
CARD = "#181B24"
BORDER = "#262A36"
TEXT = "#E8EAF0"
MUTED = "#8A90A2"
ACCENT = "#7C5CFF"
GREEN = "#3DDC84"
GREEN_BG = "#16261E"
RED = "#FF5C5C"
RED_BG = "#2A1719"
PRESSED = "#2F6BFF"
IDLE = "#232735"
ORANGE = "#FF9F1C"  # charging glow, as on a PS4
NOTICE_OUTLINE = "#9D85FF"
NOTICE_DOT = "#B9A8FF"
NOTICE_FILL = 0.28  # pill opacity; 0.40 under the mouse
NOTICE_HOVER_FILL = 0.40
NOTICE_TICK_MS, NOTICE_REST_TICK_MS = 33, 100
GLOW_NOTE = "Charging: the light bar pulses orange. Your color comes back at 100%."

PRESETS = [
    "#FF3B3B", "#FF9F1C", "#3DDC84", "#22D3EE",
    "#2F6BFF", "#7C5CFF", "#FFFFFF", "#000000",
]
DEFAULT_COLOR: Rgb = (0x7C, 0x5C, 0xFF)
STEAM_NOTE = "Steam Input can override the light bar. Close Steam or disable PlayStation support."
EMPTY_TITLE = "No controller found"
EMPTY_BODY = "Pair a controller over Bluetooth (hold Share + PS until the light bar flashes) or plug it in with a USB cable."
PS5_TITLE = "PS5 support is on the way"
PS5_BODY = "MexaPad sees this DualSense, but does not read its buttons, battery or light bar yet."

FACE_LAYOUT = {  # button -> top-left of its circle inside the buttons card
    Button.TRIANGLE: (132, 48),
    Button.SQUARE: (72, 100),
    Button.CIRCLE: (192, 100),
    Button.CROSS: (132, 152),
}
FACE_DIAMETER = 48
STICK_RING = 120
STICK_DOT = 22
CHIP_ROWS = [
    [Button.DPAD_UP, Button.DPAD_RIGHT, Button.DPAD_DOWN, Button.DPAD_LEFT, Button.PS],
    [Button.L1, Button.R1, Button.L2, Button.R2, Button.TOUCHPAD],
    [Button.L3, Button.R3, Button.SHARE, Button.OPTIONS],
]
CHIP_LABELS = {Button.OPTIONS: "Opt", Button.TOUCHPAD: "Touch"}


@dataclass
class Tab:
    """What the window knows about one connected controller."""

    controller: DiscoveredController
    name: str
    color: Rgb | None
    brightness: int = 100
    state: ControllerState | None = None
    raw: tuple[int, int] = (0, 0)
    note: tuple[str, str] = (STEAM_NOTE, MUTED)


def _pick_family(candidates: list[str]) -> str:
    available = set(tkfont.families())
    return next((name for name in candidates if name in available), candidates[-1])


def _hex_to_rgb(color: str) -> Rgb:
    value = int(color.lstrip("#"), 16)
    return (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF


def _mix(rgb: Rgb, base: str, alpha: float) -> str:
    """Paint rgb over a background at the given opacity (Tk has no alpha)."""
    under = _hex_to_rgb(base)
    return color_hex(tuple(round(c * alpha + b * (1 - alpha)) for c, b in zip(rgb, under)))  # type: ignore[arg-type]


def _tone(enabled: bool) -> Callable[[str], str]:
    """Colors for a sidebar control: as they are, or dimmed when it is off."""
    if enabled:
        return lambda color: color
    return lambda color: _mix(_hex_to_rgb(color), SIDEBAR_BG, 0.3)


def _fade(color: str) -> str:
    """Mix a color halfway into the card background (Tk has no alpha)."""
    rgb, card = _hex_to_rgb(color), _hex_to_rgb(CARD)
    return color_hex(tuple((a + b) // 2 for a, b in zip(rgb, card)))  # type: ignore[arg-type]


class MexaPadWindow:
    def __init__(
        self,
        root: tk.Tk,
        manager_factory: Callable[[queue.Queue], ControllerManager] | None = None,
    ) -> None:
        self.root = root
        root.title("MexaPad")
        self.icon = tk.PhotoImage(file=str(ICON_PNG))  # keep a reference or Tk drops it
        # iconphoto alone: adding iconbitmap afterwards drops the taskbar icon on Windows.
        root.iconphoto(True, self.icon)
        root.configure(bg=BG)
        root.resizable(False, False)

        sans = _pick_family(["Inter", "Segoe UI", "Helvetica"])
        mono = _pick_family(["JetBrains Mono", "Cascadia Mono", "Consolas", "Courier"])
        # Negative sizes are pixels, so text matches the pixel-based layout.
        self.f_title = (sans, -28, "bold")
        self.f_brand = (sans, -24, "bold")
        self.f_big = (sans, -48, "bold")
        self.f_body = (sans, -13)
        self.f_body_bold = (sans, -13, "bold")
        self.f_label = (sans, -11, "bold")
        self.f_small = (sans, -11)
        self.f_tiny = (sans, -9, "bold")
        self.f_glyph = (sans, -22)
        self.f_mono = (mono, -20, "bold")
        self.f_mono_small = (mono, -14, "bold")

        self.sidebar = tk.Canvas(root, width=SIDEBAR_WIDTH, height=HEIGHT, bg=SIDEBAR_BG, highlightthickness=0)
        self.sidebar.pack(side="left")
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left")

        self.tabs: dict[str, Tab] = {}
        self.selected: str | None = None
        self.selected_color: Rgb = DEFAULT_COLOR
        self.brightness = 100
        self.apply_enabled = True
        self.events: queue.Queue = queue.Queue()
        if manager_factory is None:
            from mexapad.app import build_manager

            manager_factory = build_manager
        self.manager = manager_factory(self.events)
        self.low_battery = LowBatteryWatch(self.manager.settings.low_battery_percent)
        self.full_charge = FullChargeWatch()

        self._draw_static()
        self._select_color(DEFAULT_COLOR)
        self._show_brightness()
        self._show_selected()

        self.update: Release | None = None
        self._update_checked = False
        self._check_updates()

        root.protocol("WM_DELETE_WINDOW", self._close)
        self._scan()
        root.after(POLL_MS, self._poll_events)

    # ---- drawing helpers -------------------------------------------------

    @staticmethod
    def _round_points(x1, y1, x2, y2, r):
        return [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
            x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]

    def _round_rect(self, x1, y1, x2, y2, r, **kwargs):
        return self.canvas.create_polygon(self._round_points(x1, y1, x2, y2, r), smooth=True, **kwargs)

    def _text(self, x, y, text, font, fill=TEXT, anchor="nw", **kwargs):
        return self.canvas.create_text(x, y, text=text, font=font, fill=fill, anchor=anchor, **kwargs)

    def _card(self, x, title):
        y = 112
        self._round_rect(x, y, x + 312, y + 420, 16, fill=CARD, outline=BORDER)
        self._text(x + 24, y + 24, title, self.f_label, MUTED)
        return x, y

    def _clickable(self, item, callback):
        self.canvas.tag_bind(item, "<Button-1>", lambda _event: callback())
        self.canvas.tag_bind(item, "<Enter>", lambda _e: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind(item, "<Leave>", lambda _e: self.canvas.config(cursor=""))

    # ---- static layout ---------------------------------------------------

    def _draw_static(self) -> None:
        c = self.canvas
        self.title = self._text(32, 24, "", self.f_title)
        self.subtitle = self._text(32, 66, "", self.f_body, MUTED)
        self.identify_items = (
            self._round_rect(848, 32, 1008, 64, 16, fill=IDLE, outline=ACCENT),
            self._text(928, 48, "Blink to find ✦", self.f_body_bold, ACCENT, anchor="center"),
        )
        for item in self.identify_items:
            self._clickable(item, self._identify)
        power_items = (
            self._round_rect(696, 32, 836, 64, 16, fill=IDLE, outline=BORDER),
            self._text(766, 48, "Power off ⏻", self.f_body_bold, TEXT, anchor="center"),
        )
        for item in power_items:
            self._clickable(item, self._power_off)
        self.header_items = self.identify_items + power_items

        self._draw_battery_card()
        self._draw_buttons_card()
        self._draw_lightbar_card()
        self._draw_sticks_card()

        self.overlay = (
            c.create_rectangle(0, 100, WIDTH, 745, fill=BG, outline=""),
            self._text(WIDTH / 2, 360, "", self.f_title, TEXT, anchor="center"),
            self._text(WIDTH / 2, 410, "", self.f_body, MUTED, anchor="center", width=520, justify="center"),
        )

        self._text(32, 760, f"MexaPad {__version__} · reads controllers over HID", self.f_small, MUTED, anchor="w")
        self._draw_update_notice()
        link = self._text(1008, 760, "Zevaken", self.f_body_bold, ACCENT, anchor="e")
        made_by = self._text(c.bbox(link)[0] - 4, 760, "Made by", self.f_body_bold, MUTED, anchor="e")
        for item in (link, made_by):
            self._clickable(item, lambda: webbrowser.open(SIGNATURE_URL))

    def _draw_battery_card(self) -> None:
        x, y = self._card(32, "BATTERY")
        self.battery_percent = self._text(x + 24, y + 46, "--", self.f_big)
        self.battery_level = self._text(x + 24, y + 112, "", self.f_body, MUTED)
        self._round_rect(x + 24, y + 148, x + 288, y + 162, 7, fill=IDLE, outline="")
        self.battery_fill = self._round_rect(x + 24, y + 148, x + 25, y + 162, 7, fill=GREEN, outline="")
        self.charge_badge = self._round_rect(x + 24, y + 186, x + 168, y + 216, 15, fill=IDLE, outline="")
        self.charge_text = self._text(x + 96, y + 201, "", self.f_body_bold, MUTED, anchor="center")
        self.charge_bolt = self._bolt(self.canvas, 0, 0, 14, GREEN)
        self.canvas.itemconfig(self.charge_bolt, state="hidden")
        self.charge_hint = self._text(
            x + 24, y + 236, "", self.f_body, MUTED, width=264
        )
        self.canvas.create_line(x + 24, y + 320, x + 288, y + 320, fill=BORDER)
        self._text(x + 24, y + 338, "RAW STATUS BYTE", self.f_label, MUTED)
        self.raw_status = self._text(x + 24, y + 358, "--", self.f_mono, ACCENT)
        self.battery_card_origin = (x, y)

    def _draw_buttons_card(self) -> None:
        x, y = self._card(364, "LIVE BUTTONS")
        self.button_items: dict[Button, tuple[int, int]] = {}
        for button, (bx, by) in FACE_LAYOUT.items():
            oval = self.canvas.create_oval(
                x + bx, y + by, x + bx + FACE_DIAMETER, y + by + FACE_DIAMETER,
                fill=IDLE, outline=BORDER,
            )
            glyph = self._text(
                x + bx + FACE_DIAMETER / 2, y + by + FACE_DIAMETER / 2,
                BUTTON_SYMBOLS[button], self.f_glyph, MUTED, anchor="center",
            )
            self.button_items[button] = (oval, glyph)

        chip_w, chip_h, gap = 48, 24, 6
        for row_index, row in enumerate(CHIP_ROWS):
            cy = y + 238 + row_index * (chip_h + gap)
            for col_index, button in enumerate(row):
                cx = x + 24 + col_index * (chip_w + gap)
                chip = self._round_rect(cx, cy, cx + chip_w, cy + chip_h, 12, fill=IDLE, outline="")
                label = self._text(
                    cx + chip_w / 2, cy + chip_h / 2,
                    CHIP_LABELS.get(button, BUTTON_SYMBOLS[button]),
                    self.f_small, MUTED, anchor="center",
                )
                self.button_items[button] = (chip, label)

        self.trigger_bars = {}
        for index, name in enumerate(("L2", "R2")):
            tx = x + 24 + index * 136
            self._text(tx, y + 343, name, self.f_label, MUTED, anchor="w")
            self._round_rect(tx + 24, y + 338, tx + 128, y + 348, 5, fill=IDLE, outline="")
            self.trigger_bars[name] = self._round_rect(tx + 24, y + 338, tx + 34, y + 348, 5, fill=PRESSED, outline="")
        self.trigger_origin = (x, y)

        self.pressed_text = self._text(x + 24, y + 210, "Pressed: -", self.f_body_bold)
        self._text(x + 24, y + 364, "RAW BUTTON BYTE", self.f_label, MUTED)
        self.raw_buttons = self._text(x + 24, y + 382, "--", self.f_mono, ACCENT)

    def _draw_lightbar_card(self) -> None:
        x, y = self._card(696, "LIGHT BAR")
        self.preview = self._round_rect(x + 24, y + 48, x + 288, y + 84, 18, fill=ACCENT, outline="")
        self.color_label = self._text(x + 24, y + 96, "", self.f_mono_small)
        self._text(x + 24, y + 126, "PRESETS", self.f_label, MUTED)
        self.preset_items = {}
        self.preset_owners: dict[str, str | None] = {}
        self.preset_rings: dict[str, int] = {}
        for index, color in enumerate(PRESETS):
            px = x + 24 + index * 33
            dot = self.canvas.create_oval(px, y + 146, px + 26, y + 172, fill=color, outline=BORDER, width=1)
            ring = self.canvas.create_oval(px - 5, y + 141, px + 31, y + 177, outline="#FFFFFF", width=2, state="hidden")
            badge = self.canvas.create_oval(px + 16, y + 140, px + 32, y + 156, fill=TEXT, outline=CARD, width=2, state="hidden")
            badge_text = self._text(px + 24, y + 148, "", self.f_tiny, BG, anchor="center", state="hidden")
            self.preset_items[color] = (dot, badge, badge_text)
            self.preset_rings[color] = ring
            for item in (dot, badge, badge_text):
                self.canvas.tag_bind(item, "<Button-1>", lambda _e, color=color: self._pick_preset(color))
                self.canvas.tag_bind(item, "<Enter>", lambda _e, color=color: self._hover_preset(color))
                self.canvas.tag_bind(item, "<Leave>", lambda _e: self._leave_preset())

        self._text(x + 24, y + 190, "CUSTOM RGB", self.f_label, MUTED)
        self.rgb_vars = {}
        self.entry_windows = []
        for index, key in enumerate("RGB"):
            fx = x + 24 + index * 92
            self._round_rect(fx, y + 210, fx + 80, y + 246, 10, fill=IDLE, outline="")
            self._text(fx + 12, y + 228, key, self.f_body_bold, MUTED, anchor="w")
            var = tk.StringVar()
            entry = tk.Entry(
                self.root, textvariable=var, width=4, bd=0, relief="flat",
                bg=IDLE, fg=TEXT, insertbackground=TEXT, font=self.f_body_bold,
            )
            entry.bind("<Return>", lambda _e: self._apply_color())
            entry.bind("<KeyRelease>", lambda _e: self._preview_from_fields())
            self.entry_windows.append(self.canvas.create_window(fx + 30, y + 228, window=entry, anchor="w"))
            self.rgb_vars[key] = var

        self._text(x + 24, y + 262, "BRIGHTNESS", self.f_label, MUTED)
        self.brightness_text = self._text(x + 288, y + 262, "", self.f_body_bold, TEXT, anchor="ne")
        self.slider_left, self.slider_right = x + 32, x + 280
        self.slider_y = y + 290
        track = self._round_rect(self.slider_left - 8, self.slider_y - 3, self.slider_right + 8, self.slider_y + 3, 3, fill=IDLE, outline="")
        self.slider_fill = self._round_rect(self.slider_left - 8, self.slider_y - 3, self.slider_right, self.slider_y + 3, 3, fill=ACCENT, outline="")
        self.slider_knob = self.canvas.create_oval(0, 0, 16, 16, fill="#FFFFFF", outline="")
        for item in (track, self.slider_fill, self.slider_knob):
            self.canvas.tag_bind(item, "<Button-1>", self._drag_brightness)
            self.canvas.tag_bind(item, "<B1-Motion>", self._drag_brightness)
            self.canvas.tag_bind(item, "<ButtonRelease-1>", lambda _e: self._brightness_released())
            self.canvas.tag_bind(item, "<Enter>", lambda _e: self.canvas.config(cursor="hand2"))
            self.canvas.tag_bind(item, "<Leave>", lambda _e: self.canvas.config(cursor=""))

        self.apply_button = self._round_rect(x + 24, y + 312, x + 288, y + 352, 12, fill=ACCENT, outline="")
        self.apply_label = self._text(x + 156, y + 332, "Apply color", self.f_body_bold, "#FFFFFF", anchor="center")
        for item in (self.apply_button, self.apply_label):
            self._clickable(item, self._apply_color)
        self.light_note = self._text(x + 24, y + 364, STEAM_NOTE, self.f_small, MUTED, width=264)

    def _draw_sticks_card(self) -> None:
        x, y = 32, 552
        self._round_rect(x, y, x + 976, y + 188, 16, fill=CARD, outline=BORDER)
        self._text(x + 24, y + 24, "STICKS", self.f_label, MUTED)
        self.sticks = {}
        for index, name in enumerate(("Left", "Right")):
            rx, ry = x + 24 + index * 492, y + 50
            ring = self.canvas.create_oval(rx, ry, rx + STICK_RING, ry + STICK_RING, fill=IDLE, outline=BORDER, width=2)
            self.canvas.create_line(rx + STICK_RING / 2, ry + 8, rx + STICK_RING / 2, ry + STICK_RING - 8, fill=BORDER)
            self.canvas.create_line(rx + 8, ry + STICK_RING / 2, rx + STICK_RING - 8, ry + STICK_RING / 2, fill=BORDER)
            dot = self.canvas.create_oval(0, 0, STICK_DOT, STICK_DOT, fill=PRESSED, outline="")
            self._text(rx + STICK_RING + 24, ry + 18, f"{name.upper()} STICK", self.f_label, MUTED)
            values = self._text(rx + STICK_RING + 24, ry + 40, "", self.f_mono_small)
            self._text(rx + STICK_RING + 24, ry + 66, f"Press it for {'L3' if index == 0 else 'R3'}", self.f_small, MUTED)
            self.sticks[name] = (ring, dot, values, rx, ry)

    def _paint_stick(self, name: str, position: tuple[int, int], clicked: bool) -> None:
        ring, dot, values, rx, ry = self.sticks[name]
        travel = STICK_RING - STICK_DOT - 8
        cx = rx + 4 + travel * position[0] / 255
        cy = ry + 4 + travel * position[1] / 255
        self.canvas.coords(dot, cx, cy, cx + STICK_DOT, cy + STICK_DOT)
        self.canvas.itemconfig(ring, outline=PRESSED if clicked else BORDER)
        self.canvas.itemconfig(values, text=f"X {position[0]:3d}  Y {position[1]:3d}")

    # ---- light bar -------------------------------------------------------

    def _effective_color(self) -> Rgb:
        return apply_brightness(self.selected_color, self.brightness)

    def _select_color(self, rgb: Rgb) -> None:
        self.selected_color = rgb
        for key, value in zip("RGB", rgb):
            self.rgb_vars[key].set(str(value))
        self._show_color()

    def _show_color(self) -> None:
        selected_hex = color_hex(self.selected_color)
        # The real light bar is still bright at 20%; a literal preview would look black.
        preview = _mix(self.selected_color, CARD, 0.25 + 0.75 * self.brightness / 100) if self.brightness else IDLE
        label = f"{selected_hex} · {self.brightness}%"
        if self._glowing():
            preview, label = _mix(_hex_to_rgb(ORANGE), CARD, 0.7), "Charging glow · pulsing"
        self.canvas.itemconfig(self.preview, fill=preview)
        self.canvas.itemconfig(self.color_label, text=label)
        used = self.manager.used_colors(self.selected) if self.selected else []
        for color, (dot, badge, badge_text) in self.preset_items.items():
            selected = color == selected_hex
            owner = next((name for name, rgb in used if color_distance(_hex_to_rgb(color), rgb) < MIN_DISTANCE), None)
            self.preset_owners[color] = owner
            # A ring with a dark gap stays visible on light colors (green, white).
            self.canvas.itemconfig(dot, outline=BORDER, width=1, fill=_fade(color) if owner else color)
            self.canvas.itemconfig(self.preset_rings[color], state="normal" if selected else "hidden")
            badge_state = "normal" if owner else "hidden"
            self.canvas.itemconfig(badge, state=badge_state)
            self.canvas.itemconfig(badge_text, state=badge_state, text=owner.split()[-1] if owner else "")
        self._check_conflict()

    def _pick_preset(self, color: str) -> None:
        if self.preset_owners.get(color) is None:
            self._select_color(_hex_to_rgb(color))

    def _hover_preset(self, color: str) -> None:
        owner = self.preset_owners.get(color)
        self.canvas.config(cursor="no" if owner else "hand2")
        if owner:
            self._note(f"Used by {owner}. Pick another color.", MUTED, remember=False)

    def _leave_preset(self) -> None:
        self.canvas.config(cursor="")
        self._check_conflict()

    def _check_conflict(self) -> None:
        tab = self.tabs.get(self.selected or "")
        problem = None
        if tab is not None:
            problem = self.manager.check_color(tab.controller.key, self.selected_color, self.brightness)
        self.apply_enabled = tab is not None and problem is None
        self.canvas.itemconfig(self.apply_button, fill=ACCENT if self.apply_enabled else IDLE)
        self.canvas.itemconfig(self.apply_label, fill="#FFFFFF" if self.apply_enabled else MUTED)
        if problem is not None:
            self._note(f"{problem}. Pick a different color so you can tell them apart.", RED, remember=False)
        elif self._glowing():
            self._note(GLOW_NOTE, ORANGE, remember=False)
        elif tab is not None:
            self._note(*tab.note, remember=False)

    def _glowing(self) -> bool:
        """Whether the selected controller's light bar is pulsing orange right now."""
        tab = self.tabs.get(self.selected or "")
        return (
            tab is not None and tab.state is not None and self.manager.settings.charging_glow
            and tab.state.charging_below_full
        )

    def _show_brightness(self) -> None:
        knob_x = self.slider_left + (self.slider_right - self.slider_left) * self.brightness / 100
        self.canvas.coords(self.slider_knob, knob_x - 8, self.slider_y - 8, knob_x + 8, self.slider_y + 8)
        self._reshape_round_rect(self.slider_fill, self.slider_left - 8, self.slider_y - 3, knob_x, self.slider_y + 3, 3)
        self.canvas.itemconfig(self.brightness_text, text=f"{self.brightness}%")
        self._show_color()

    def _drag_brightness(self, event: tk.Event) -> None:
        ratio = (event.x - self.slider_left) / (self.slider_right - self.slider_left)
        self.brightness = round(min(1.0, max(0.0, ratio)) * 100)
        self._show_brightness()

    def _brightness_released(self) -> None:
        if self.apply_enabled:
            self._apply_color()

    def _read_fields(self) -> Rgb | None:
        try:
            red, green, blue = (int(self.rgb_vars[key].get()) for key in "RGB")
        except ValueError:
            return None
        rgb = (red, green, blue)
        return rgb if all(0 <= value <= 255 for value in rgb) else None

    def _preview_from_fields(self) -> None:
        rgb = self._read_fields()
        if rgb is not None:
            self.selected_color = rgb
            self._show_color()

    def _apply_color(self) -> None:
        rgb = self._read_fields()
        if rgb is None:
            self._note("Each channel must be a number from 0 to 255.", RED)
            return
        self.selected_color = rgb
        self._show_color()
        tab = self.tabs.get(self.selected or "")
        if tab is None or not self.apply_enabled:
            return
        problem = self.manager.set_color(tab.controller.key, rgb, self.brightness)
        if problem is None:
            tab.color, tab.brightness = rgb, self.brightness
            self._note("Sending color…", MUTED)
            self._draw_sidebar()

    def _power_off(self) -> None:
        if self.selected is None:
            return
        problem = self.manager.power_off(self.selected)
        if problem is None:
            self._note("Powering off…", MUTED)
        else:
            self._note(problem, RED)

    def _warn_low_battery(self, tab: Tab) -> None:
        percent = tab.state.battery_percent if tab.state else self.low_battery.threshold
        show_toast(f"{tab.name} battery low", f"{percent}% left. Plug it in to charge.")
        if self.manager.settings.low_battery_blink:
            self.manager.identify(tab.controller.key)

    def _toggle_blink(self) -> None:
        self.manager.settings.low_battery_blink = not self.manager.settings.low_battery_blink
        self.manager.save_settings()
        self._draw_sidebar()

    def _toggle_glow(self) -> None:
        self.manager.set_charging_glow(not self.manager.settings.charging_glow)
        self._draw_sidebar()
        self._show_color()

    def _toggle_notify_full(self) -> None:
        self.manager.settings.notify_full = not self.manager.settings.notify_full
        self.manager.save_settings()
        self._draw_sidebar()

    def _toggle_updates(self) -> None:
        self.manager.settings.check_updates = not self.manager.settings.check_updates
        self.manager.save_settings()
        self._check_updates()
        self._show_update()
        self._draw_sidebar()

    def _check_updates(self) -> None:
        """Ask once per run, in the background; the answer arrives as an event."""
        if self.manager.settings.check_updates and not self._update_checked:
            self._update_checked = True
            start_update_check(self.events.put)

    def _draw_update_notice(self) -> None:
        """A pill in the footer that fades in, pulses three times, then rests."""
        c = self.canvas
        self.notice_glow = self._round_rect(0, 0, 1, 1, 16, fill=BG, outline="", state="hidden")
        self.notice_pill = self._round_rect(0, 0, 1, 1, 12, fill=BG, outline="", state="hidden")
        self.notice_dot = c.create_oval(0, 0, 1, 1, fill=BG, outline="", state="hidden")
        self.notice_text = self._text(0, 760, "", self.f_body_bold, BG, anchor="w", state="hidden")
        self.notice_items = (self.notice_glow, self.notice_pill, self.notice_dot, self.notice_text)
        self._notice_started = 0.0
        self._notice_hover = False
        self._notice_job: str | None = None
        for item in self.notice_items:
            c.tag_bind(item, "<Button-1>", lambda _e: self._open_update())
            c.tag_bind(item, "<Enter>", lambda _e: self._hover_notice(True))
            c.tag_bind(item, "<Leave>", lambda _e: self._hover_notice(False))

    def _show_update(self) -> None:
        c = self.canvas
        if self._notice_job is not None:
            self.root.after_cancel(self._notice_job)
            self._notice_job = None
        if self.update is None or not self.manager.settings.check_updates:
            for item in self.notice_items:
                c.itemconfig(item, state="hidden")
            return
        text = f"MexaPad {self.update.version} is available · Download ↗"
        for item in self.notice_items:
            c.itemconfig(item, state="normal")  # bbox is None while an item is hidden
        c.itemconfig(self.notice_text, text=text)
        x1, _, x2, _ = c.bbox(self.notice_text)
        width, top, bottom = x2 - x1 + 42, 748, 772
        left = round(WIDTH / 2 - width / 2)
        # Radii stay under half the height: smoothing flattens the ends otherwise.
        c.coords(self.notice_glow, *self._round_points(left - 5, top - 5, left + width + 5, bottom + 5, 14))
        c.coords(self.notice_pill, *self._round_points(left, top, left + width, bottom, 10))
        c.coords(self.notice_dot, left + 12, 756, left + 20, 764)
        c.coords(self.notice_text, left + 28, 760)
        self._notice_started = time.monotonic()
        self._animate_notice()

    def _hover_notice(self, inside: bool) -> None:
        self._notice_hover = inside
        self.canvas.config(cursor="hand2" if inside else "")
        self._paint_notice()

    def _animate_notice(self) -> None:
        elapsed = self._paint_notice()
        tick = NOTICE_TICK_MS if elapsed < NOTICE_REST_MS else NOTICE_REST_TICK_MS
        self._notice_job = self.root.after(tick, self._animate_notice)

    def _paint_notice(self) -> float:
        """Draw the notice for the time since it appeared; returns that time in ms."""
        elapsed = (time.monotonic() - self._notice_started) * 1000
        frame = notice_frame(elapsed)
        accent = _hex_to_rgb(ACCENT)
        fill = _mix(accent, BG, (NOTICE_HOVER_FILL if self._notice_hover else NOTICE_FILL) * frame.fade)
        c = self.canvas
        c.itemconfig(self.notice_glow, fill=_mix(accent, BG, frame.glow * frame.fade))
        c.itemconfig(self.notice_pill, fill=fill, outline=_mix(_hex_to_rgb(NOTICE_OUTLINE), BG, frame.fade))
        c.itemconfig(self.notice_dot, fill=_mix(_hex_to_rgb(NOTICE_DOT), fill, frame.dot * frame.fade))
        c.itemconfig(self.notice_text, fill=_mix((255, 255, 255), BG, frame.fade))
        return elapsed

    def _open_update(self) -> None:
        if self.update is not None:
            webbrowser.open(self.update.url)

    def _set_idle(self, minutes: int) -> None:
        self.manager.set_idle_minutes(minutes)
        self._draw_sidebar()

    def _set_low_battery(self, percent: int) -> None:
        self.manager.settings.low_battery_percent = percent
        self.low_battery.threshold = percent
        self.manager.save_settings()
        self._draw_sidebar()

    def _identify(self) -> None:
        if self.selected is not None and self.tabs[self.selected].controller.supported:
            self.manager.identify(self.selected)

    def _note(self, text: str, color: str, remember: bool = True) -> None:
        tab = self.tabs.get(self.selected or "")
        if remember and tab is not None:
            tab.note = (text, color)
        self.canvas.itemconfig(self.light_note, text=text, fill=color)

    # ---- controller events ----------------------------------------------

    def _scan(self) -> None:
        try:
            self.manager.scan()
        except OSError as error:
            self._note(f"Could not list controllers: {error}", RED)
        self.root.after(SCAN_MS, self._scan)

    def _poll_events(self) -> None:
        sidebar_dirty = False
        while not self.events.empty():
            event = self.events.get_nowait()
            if isinstance(event, ControllerFound):
                self._upsert(event)
                sidebar_dirty = True
            elif isinstance(event, ControllerLost):
                self.tabs.pop(event.key, None)
                self.low_battery.forget(event.key)
                self.full_charge.forget(event.key)
                if self.selected == event.key:
                    self.selected = None
                    self._show_selected()
                sidebar_dirty = True
            elif isinstance(event, StateUpdated) and event.key in self.tabs:
                tab = self.tabs[event.key]
                before = tab.state
                tab.state, tab.raw = event.state, (event.raw_buttons, event.raw_status)
                if before is None or (before.battery_percent, before.charge_status) != (
                    event.state.battery_percent, event.state.charge_status,
                ):
                    sidebar_dirty = True
                if event.key == self.selected:
                    self._show_state(event.state, *tab.raw)
                if self.low_battery.check(event.key, event.state):
                    self._warn_low_battery(tab)
                if self.full_charge.check(event.key, event.state) and self.manager.settings.notify_full:
                    show_toast(f"{tab.name} is fully charged", "100% on cable. You can unplug it.")
            elif isinstance(event, ColorApplied) and event.key in self.tabs:
                tab = self.tabs[event.key]
                shown = color_hex(tab.color) if tab.color else color_hex(event.rgb)
                tab.note = (f"Light bar set to {shown} at {tab.brightness}%.", GREEN)
                if event.key == self.selected:
                    self._check_conflict()
            elif isinstance(event, UpdateFound):
                self.update = event.release
                self._show_update()
            elif isinstance(event, IdleExpired):
                self.manager.power_off(event.key)  # on cable it just stays on
            elif isinstance(event, WorkerError) and event.key in self.tabs:
                self.tabs[event.key].note = (event.message, RED)
                if event.key == self.selected:
                    self._check_conflict()
        if sidebar_dirty:
            if self.selected is None and self.tabs:
                self._select_tab(self._ordered_tabs()[0].controller.key)
            self._draw_sidebar()
            self._show_color()  # who uses which color may have changed
        self.root.after(POLL_MS, self._poll_events)

    def _upsert(self, event: ControllerFound) -> None:
        key = event.controller.key
        tab = self.tabs.get(key)
        if tab is None:
            self.tabs[key] = Tab(event.controller, event.name, event.color, event.brightness)
        else:
            tab.controller, tab.name = event.controller, event.name
        if key == self.selected:
            self._show_header()

    def _ordered_tabs(self) -> list[Tab]:
        order = list(Generation)
        return sorted(
            self.tabs.values(),
            key=lambda tab: (order.index(tab.controller.generation), int(tab.name.split()[-1])),
        )

    def _select_tab(self, key: str) -> None:
        self.selected = key
        tab = self.tabs[key]
        self.brightness = tab.brightness
        self._select_color(tab.color or DEFAULT_COLOR)
        self._show_brightness()
        self._show_selected()
        self._draw_sidebar()

    def _show_selected(self) -> None:
        tab = self.tabs.get(self.selected or "")
        if tab is None:
            self._show_overlay(EMPTY_TITLE, EMPTY_BODY)
            self.canvas.itemconfig(self.title, text="MexaPad")
            self.canvas.itemconfig(self.subtitle, text="Looking for controllers…")
            for item in self.header_items:
                self.canvas.itemconfig(item, state="hidden")
            return
        self._show_header()
        if not tab.controller.supported:
            self._show_overlay(PS5_TITLE, PS5_BODY)
            return
        self._show_overlay(None, None)
        if tab.state is None:
            self._clear_state()
        else:
            self._show_state(tab.state, *tab.raw)

    def _show_header(self) -> None:
        tab = self.tabs[self.selected or ""]
        controller = tab.controller
        mac = controller.mac.upper() if controller.mac else "MAC unknown"
        self.canvas.itemconfig(self.title, text=tab.name)
        self.canvas.itemconfig(self.subtitle, text=f"{controller.model} · {controller.connection} · {mac}")
        for item in self.header_items:
            self.canvas.itemconfig(item, state="normal" if controller.supported else "hidden")

    def _show_overlay(self, title: str | None, body: str | None) -> None:
        state = "hidden" if title is None else "normal"
        for item in self.overlay:
            self.canvas.itemconfig(item, state=state)
            self.canvas.tag_raise(item)
        self.canvas.itemconfig(self.overlay[1], text=title or "")
        self.canvas.itemconfig(self.overlay[2], text=body or "")
        for window in self.entry_windows:
            self.canvas.itemconfig(window, state="normal" if title is None else "hidden")

    def _draw_sidebar(self) -> None:
        sb = self.sidebar
        sb.delete("all")
        sb.create_line(SIDEBAR_WIDTH - 1, 0, SIDEBAR_WIDTH - 1, HEIGHT, fill=BORDER)
        sb.create_text(24, 24, text="MexaPad", font=self.f_brand, fill=TEXT, anchor="nw")
        count = len(self.tabs)
        sb.create_text(
            24, 60, text=f"{count} controller{'s' if count != 1 else ''}",
            font=self.f_body, fill=MUTED, anchor="nw",
        )
        y = 104
        tabs = self._ordered_tabs()
        for generation in Generation:
            group = [tab for tab in tabs if tab.controller.generation is generation]
            if not group:
                continue
            sb.create_text(24, y, text=generation.value.upper(), font=self.f_label, fill=MUTED, anchor="nw")
            y += 24
            for tab in group:
                self._draw_tab(tab, y)
                y += 64
            y += 12
        self._draw_settings()

    def _all_on_cable(self) -> bool:
        """True when every readable controller is plugged in: the settings below
        only act on battery, over Bluetooth."""
        readable = [tab for tab in self.tabs.values() if tab.controller.supported]
        return bool(readable) and all(tab.controller.usb is not None for tab in readable)

    def _draw_settings(self) -> None:
        settings = self.manager.settings
        on = not self._all_on_cable()
        top = HEIGHT - 304
        self.sidebar.create_line(24, top, SIDEBAR_WIDTH - 24, top, fill=BORDER)
        self.sidebar.create_text(
            24, top + 16, text="SETTINGS · ALL CONTROLLERS", font=self.f_label, fill=ACCENT, anchor="nw",
        )
        self._dropdown(
            top + 40, "AUTO POWER OFF", "idle",
            [(f"After {m} min idle" if m else "Never", m) for m in IDLE_CHOICES],
            self.manager.idle_minutes, self._set_idle, on,
        )
        self._dropdown(
            top + 108, "LOW BATTERY", "low",
            [(f"Warn at {p}%" if p else "Off", p) for p in LOW_BATTERY_CHOICES],
            settings.low_battery_percent, self._set_low_battery, on,
        )
        self._checkbox(top + 178, "Blink the light bar too", settings.low_battery_blink, "blink", self._toggle_blink, on)
        self._checkbox(top + 206, "Pulse orange while charging", settings.charging_glow, "glow", self._toggle_glow)
        self._checkbox(top + 234, "Notify when fully charged", settings.notify_full, "full", self._toggle_notify_full)
        self._checkbox(top + 262, "Check for updates", settings.check_updates, "updates", self._toggle_updates)
        if not on:
            self._draw_cable_notice(top + 56)

    def _draw_cable_notice(self, y: int) -> None:
        sb = self.sidebar
        x1, x2, y2, r = 20, SIDEBAR_WIDTH - 20, y + 112, 10
        sb.create_polygon(
            [x1 + r, y, x2 - r, y, x2, y, x2, y + r, x2, y2 - r, x2, y2,
             x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y + r, x1, y],
            smooth=True, fill="#1D2130", outline=BORDER,
        )
        sb.create_text(30, y + 14, text="🔌 All controllers on cable", font=self.f_label, fill=TEXT, anchor="nw")
        sb.create_text(
            32, y + 38, font=self.f_small, fill=MUTED, anchor="nw", width=x2 - x1 - 24,
            text="Auto power off and low battery warnings only work on battery, over Bluetooth. "
                 "Your choices stay saved.",
        )

    def _dropdown(
        self, y: int, label: str, tag: str, options: list[tuple[str, int]],
        current: int, on_pick: Callable[[int], None], enabled: bool = True,
    ) -> None:
        sb = self.sidebar
        tone = _tone(enabled)
        tag = tag if enabled else f"{tag}-off"  # old bindings stay on the live tag
        sb.create_text(24, y, text=label, font=self.f_label, fill=tone(MUTED), anchor="nw")
        x1, y1, x2, y2, r = 24, y + 22, SIDEBAR_WIDTH - 24, y + 50, 14
        sb.create_polygon(
            [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
             x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1],
            smooth=True, fill=tone(IDLE), outline=tone(BORDER), tags=tag,
        )
        value = next((text for text, option in options if option == current), str(current))
        sb.create_text(x1 + 14, (y1 + y2) / 2, text=value, font=self.f_body_bold, fill=tone(TEXT), anchor="w", tags=tag)
        sb.create_text(x2 - 14, (y1 + y2) / 2, text="▾", font=self.f_body_bold, fill=tone(MUTED), anchor="e", tags=tag)
        if not enabled:
            return

        def open_menu(_event: tk.Event) -> None:
            menu = tk.Menu(
                self.root, tearoff=0, bg="#1D2130", fg=TEXT, activebackground=ACCENT,
                activeforeground="#FFFFFF", font=self.f_body, bd=0,
            )
            for text, option in options:
                mark = "✓  " if option == current else "    "
                menu.add_command(label=mark + text, command=functools.partial(on_pick, option))
            menu.tk_popup(sb.winfo_rootx() + x1, sb.winfo_rooty() + y2 + 4)

        sb.tag_bind(tag, "<Button-1>", open_menu)
        sb.tag_bind(tag, "<Enter>", lambda _e: sb.config(cursor="hand2"))
        sb.tag_bind(tag, "<Leave>", lambda _e: sb.config(cursor=""))

    def _checkbox(
        self, y: int, label: str, checked: bool, tag: str, on_toggle: Callable[[], None], enabled: bool = True,
    ) -> None:
        sb = self.sidebar
        tone = _tone(enabled)
        tag = tag if enabled else f"{tag}-off"
        box = ACCENT if checked else IDLE
        sb.create_rectangle(24, y, 40, y + 16, fill=tone(box), outline=tone(ACCENT if checked else BORDER), tags=tag)
        if checked:
            sb.create_text(32, y + 8, text="✓", font=self.f_label, fill=tone("#FFFFFF"), anchor="center", tags=tag)
        sb.create_text(48, y + 8, text=label, font=self.f_body, fill=tone(TEXT), anchor="w", tags=tag)
        if not enabled:
            return
        sb.tag_bind(tag, "<Button-1>", lambda _e: on_toggle())
        sb.tag_bind(tag, "<Enter>", lambda _e: sb.config(cursor="hand2"))
        sb.tag_bind(tag, "<Leave>", lambda _e: sb.config(cursor=""))

    def _draw_tab(self, tab: Tab, y: int) -> None:
        sb = self.sidebar
        key = tab.controller.key
        tag = f"tab-{abs(hash(key))}"
        selected = key == self.selected
        x1, x2, y2, r = 12, SIDEBAR_WIDTH - 12, y + 56, 12
        points = [
            x1 + r, y, x2 - r, y, x2, y, x2, y + r, x2, y2 - r, x2, y2,
            x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y + r, x1, y,
        ]
        sb.create_polygon(
            points, smooth=True, tags=tag,
            fill=CARD if selected else SIDEBAR_BG, outline=ACCENT if selected else "",
        )
        if tab.color is not None:
            dot = color_hex(tab.color)  # full hue: dimmed dots looked alike
        else:
            dot = IDLE
        sb.create_oval(26, y + 15, 36, y + 25, fill=dot, outline=BORDER, tags=tag)
        sb.create_text(44, y + 12, text=tab.name, font=self.f_body_bold, fill=TEXT, anchor="nw", tags=tag)
        sb.create_text(
            44, y + 32, text=tab.controller.connection, font=self.f_small, fill=MUTED, anchor="nw", tags=tag,
        )
        right = SIDEBAR_WIDTH - 24
        if not tab.controller.supported:
            sb.create_text(right, y + 12, text="Not mapped", font=self.f_small, fill=MUTED, anchor="ne", tags=tag)
        elif tab.state is None:
            sb.create_text(right, y + 32, text="--", font=self.f_small, fill=MUTED, anchor="ne", tags=tag)
        else:
            on_cable = tab.state.charge_status is not ChargeStatus.ON_BATTERY
            low = not on_cable and tab.state.battery_percent <= self.low_battery.threshold
            color = GREEN if on_cable else RED if low else TEXT
            self._battery_icon(right - 30, y + 14, tab.state.battery_percent, color, tag)
            label = sb.create_text(
                right, y + 32, text=f"{tab.state.battery_percent}%", font=self.f_small,
                fill=GREEN if on_cable else RED if low else MUTED, anchor="ne", tags=tag,
            )
            if on_cable:
                left = sb.bbox(label)[0]
                self._bolt(sb, left - 10, y + 33, 11, GREEN, tag)
        sb.tag_bind(tag, "<Button-1>", lambda _e: self._select_tab(key))
        sb.tag_bind(tag, "<Enter>", lambda _e: sb.config(cursor="hand2"))
        sb.tag_bind(tag, "<Leave>", lambda _e: sb.config(cursor=""))

    BOLT = [(6, 0), (0, 8), (4.5, 8), (3.5, 14), (10, 5.5), (5.5, 5.5)]  # 10x14, as in Penpot

    def _bolt_points(self, x: float, y: float, height: float) -> list[float]:
        scale = height / 14
        return [value for px, py in self.BOLT for value in (x + px * scale, y + py * scale)]

    def _bolt(self, canvas: tk.Canvas, x: float, y: float, height: float, color: str, tag: str = "") -> int:
        """The charging bolt, drawn as a shape so it looks the same at every size."""
        return canvas.create_polygon(self._bolt_points(x, y, height), fill=color, outline="", tags=tag)

    def _move_bolt(self, item: int, x: float, y: float, height: float) -> None:
        self.canvas.coords(item, *self._bolt_points(x, y, height))

    def _battery_icon(self, x: int, y: int, percent: int, color: str, tag: str) -> None:
        """A small battery: 28x10 outline, a tip, and a fill that follows the charge."""
        sb = self.sidebar
        sb.create_rectangle(x, y, x + 28, y + 10, outline=MUTED, width=1, tags=tag)
        sb.create_rectangle(x + 28, y + 3, x + 30, y + 7, fill=MUTED, outline="", tags=tag)
        width = max(2, round(24 * percent / 100))
        sb.create_rectangle(x + 2, y + 2, x + 2 + width, y + 8, fill=color, outline="", tags=tag)

    def _clear_state(self) -> None:
        for item, text in (
            (self.battery_percent, "--"), (self.battery_level, ""), (self.charge_text, "--"),
            (self.charge_hint, "Waiting for the first report…"), (self.raw_status, "--"),
            (self.raw_buttons, "--"), (self.pressed_text, "Pressed: -"),
        ):
            self.canvas.itemconfig(item, text=text)
        self.canvas.itemconfig(self.charge_bolt, state="hidden")
        self.canvas.coords(self.charge_text, self.battery_card_origin[0] + 96, self.battery_card_origin[1] + 201)
        self._set_bar(self.battery_fill, self.battery_card_origin[0] + 24, 264, 0)
        self._paint_buttons(frozenset())
        self._paint_triggers(0, 0)
        for name in ("Left", "Right"):
            self._paint_stick(name, STICK_CENTER, False)

    def _show_state(self, state: ControllerState, raw_buttons: int, raw_status: int) -> None:
        c = self.canvas
        c.itemconfig(self.battery_percent, text=battery_headline(state))
        c.itemconfig(self.battery_level, text=level_caption(state))
        word, bolt = charge_badge(state)
        x = self.battery_card_origin[0]
        c.itemconfig(self.charge_text, text=word)
        c.coords(self.charge_text, x + (104 if bolt else 96), self.battery_card_origin[1] + 201)
        if bolt:
            left = c.bbox(self.charge_text)[0]
            self._move_bolt(self.charge_bolt, left - 16, self.battery_card_origin[1] + 194, 14)
        c.itemconfig(self.charge_bolt, state="normal" if bolt else "hidden")
        on_cable = state.charge_status is not ChargeStatus.ON_BATTERY
        c.itemconfig(self.charge_badge, fill=GREEN_BG if on_cable else IDLE)
        c.itemconfig(self.charge_text, fill=GREEN if on_cable else MUTED)
        c.itemconfig(
            self.charge_hint,
            text="Cable connected." if on_cable else "Plug in the USB cable to charge.",
        )
        c.itemconfig(self.raw_status, text=hex_byte(raw_status))
        c.itemconfig(self.raw_buttons, text=hex_byte(raw_buttons))
        c.itemconfig(self.pressed_text, text=f"Pressed: {pressed_summary(state)}")
        self._set_bar(self.battery_fill, self.battery_card_origin[0] + 24, 264, state.battery_percent / 100)
        self._paint_buttons(state.pressed)
        self._paint_triggers(state.l2_analog, state.r2_analog)
        self._paint_stick("Left", state.left_stick, Button.L3 in state.pressed)
        self._paint_stick("Right", state.right_stick, Button.R3 in state.pressed)

    def _set_bar(self, item, left: float, full_width: float, ratio: float) -> None:
        top = self.battery_card_origin[1] + 148
        width = max(14, full_width * ratio)
        self._reshape_round_rect(item, left, top, left + width, top + 14, 7)
        self.canvas.itemconfig(item, state="normal" if ratio > 0 else "hidden")

    def _reshape_round_rect(self, item, x1, y1, x2, y2, r) -> None:
        self.canvas.coords(
            item,
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
            x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        )

    def _paint_buttons(self, pressed: frozenset[Button]) -> None:
        for button, (shape, label) in self.button_items.items():
            on = button in pressed
            self.canvas.itemconfig(shape, fill=PRESSED if on else IDLE)
            self.canvas.itemconfig(label, fill="#FFFFFF" if on else MUTED)

    def _paint_triggers(self, l2: int, r2: int) -> None:
        x, y = self.trigger_origin
        for index, (name, value) in enumerate((("L2", l2), ("R2", r2))):
            left = x + 24 + index * 136 + 24
            width = max(10, 104 * value / 255)
            self._reshape_round_rect(self.trigger_bars[name], left, y + 338, left + width, y + 348, 5)
            self.canvas.itemconfig(self.trigger_bars[name], state="normal" if value else "hidden")

    def _close(self) -> None:
        self.manager.stop_all()
        # Give workers one read timeout to close their HID sessions.
        self.root.after(150, self.root.destroy)


def run_gui() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except (AttributeError, OSError):
            pass  # taskbar then shows the Python icon group; the window still works
    root = tk.Tk()
    # Tk prints callback errors to stderr, which the installed app does not have.
    root.report_callback_exception = lambda kind, value, tb: log.error(  # type: ignore[method-assign]
        "error in a window callback", exc_info=(kind, value, tb),
    )
    MexaPadWindow(root)
    root.mainloop()
