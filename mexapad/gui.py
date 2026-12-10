"""Desktop window that mirrors the Penpot board "MexaPad · Main window"."""

import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import font as tkfont

from mexapad.hid_source import ControllerSession, list_sony_devices
from mexapad.lightbar import Rgb, apply_brightness
from mexapad.state import STICK_CENTER, Button, ChargeStatus, ControllerState
from mexapad.view_model import (
    BUTTON_SYMBOLS,
    battery_headline,
    charge_label,
    color_hex,
    hex_byte,
    level_caption,
    pressed_summary,
)
from mexapad.worker import (
    ColorApplied,
    Connected,
    ControllerWorker,
    Disconnected,
    StateUpdated,
    WorkerError,
)

WIDTH, HEIGHT = 1040, 780
POLL_MS = 30
SIGNATURE_URL = "https://zevaken.com/en/"

BG = "#0F1117"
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

PRESETS = [
    "#FF3B3B", "#FF9F1C", "#3DDC84", "#22D3EE",
    "#2F6BFF", "#7C5CFF", "#FFFFFF", "#000000",
]
DEFAULT_COLOR: Rgb = (0x7C, 0x5C, 0xFF)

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


def _pick_family(candidates: list[str]) -> str:
    available = set(tkfont.families())
    return next((name for name in candidates if name in available), candidates[-1])


def _hex_to_rgb(color: str) -> Rgb:
    value = int(color.lstrip("#"), 16)
    return (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF


class MexaPadWindow:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("MexaPad")
        root.configure(bg=BG)
        root.resizable(False, False)

        sans = _pick_family(["Inter", "Segoe UI", "Helvetica"])
        mono = _pick_family(["JetBrains Mono", "Cascadia Mono", "Consolas", "Courier"])
        # Negative sizes are pixels, so text matches the pixel-based layout.
        self.f_title = (sans, -28, "bold")
        self.f_big = (sans, -48, "bold")
        self.f_body = (sans, -13)
        self.f_body_bold = (sans, -13, "bold")
        self.f_label = (sans, -11, "bold")
        self.f_small = (sans, -11)
        self.f_glyph = (sans, -22)
        self.f_mono = (mono, -20, "bold")
        self.f_mono_small = (mono, -14, "bold")

        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg=BG, highlightthickness=0)
        self.canvas.pack()

        self.selected_color: Rgb = DEFAULT_COLOR
        self.brightness = 100
        self.color_sent = False
        self.events: queue.Queue = queue.Queue()
        self.worker = ControllerWorker(self.events, list_sony_devices, ControllerSession)
        self.thread = threading.Thread(target=self.worker.run, daemon=True)

        self._draw_static()
        self._show_disconnected("Looking for a controller…")
        self._select_color(DEFAULT_COLOR)
        self._show_brightness()

        root.protocol("WM_DELETE_WINDOW", self._close)
        self.thread.start()
        root.after(POLL_MS, self._poll_events)

    # ---- drawing helpers -------------------------------------------------

    def _round_rect(self, x1, y1, x2, y2, r, **kwargs):
        points = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
            x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, **kwargs)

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
        self._text(32, 24, "MexaPad", self.f_title)
        self.subtitle = self._text(32, 66, "", self.f_body, MUTED)
        self.pill = self._round_rect(852, 32, 1008, 64, 16, fill=GREEN_BG, outline="")
        self.pill_dot = c.create_oval(870, 44, 878, 52, fill=GREEN, outline="")
        self.pill_text = self._text(888, 48, "", self.f_body_bold, GREEN, anchor="w")

        self._draw_battery_card()
        self._draw_buttons_card()
        self._draw_lightbar_card()
        self._draw_sticks_card()

        self._text(32, 760, "MexaPad · reads the controller over HID · ready for DualSense", self.f_small, MUTED, anchor="w")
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
        for index, color in enumerate(PRESETS):
            px = x + 24 + index * 33
            dot = self.canvas.create_oval(px, y + 146, px + 26, y + 172, fill=color, outline=BORDER, width=1)
            self.preset_items[color] = dot
            self._clickable(dot, lambda color=color: self._select_color(_hex_to_rgb(color)))

        self._text(x + 24, y + 190, "CUSTOM RGB", self.f_label, MUTED)
        self.rgb_vars = {}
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
            self.canvas.create_window(fx + 30, y + 228, window=entry, anchor="w")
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

        apply = self._round_rect(x + 24, y + 312, x + 288, y + 352, 12, fill=ACCENT, outline="")
        apply_label = self._text(x + 156, y + 332, "Apply color", self.f_body_bold, "#FFFFFF", anchor="center")
        for item in (apply, apply_label):
            self._clickable(item, self._apply_color)
        self.light_note = self._text(
            x + 24, y + 364,
            "Steam Input can override the light bar. Close Steam or disable PlayStation support.",
            self.f_small, MUTED, width=264,
        )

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
        self.canvas.itemconfig(self.preview, fill=color_hex(self._effective_color()))
        self.canvas.itemconfig(self.color_label, text=f"{selected_hex} · {self.brightness}%")
        for color, dot in self.preset_items.items():
            selected = color == selected_hex
            self.canvas.itemconfig(dot, outline="#FFFFFF" if selected else BORDER, width=2 if selected else 1)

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
        if self.color_sent:
            self.worker.request_color(self._effective_color())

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
        self.color_sent = True
        self.worker.request_color(self._effective_color())
        self._note("Sending color…", MUTED)

    def _note(self, text: str, color: str) -> None:
        self.canvas.itemconfig(self.light_note, text=text, fill=color)

    # ---- controller events ----------------------------------------------

    def _poll_events(self) -> None:
        while not self.events.empty():
            event = self.events.get_nowait()
            if isinstance(event, Connected):
                transport = "Bluetooth" if event.bluetooth else "USB"
                self._show_connected(f"{event.model} · {transport}")
            elif isinstance(event, Disconnected):
                self._show_disconnected(event.reason)
            elif isinstance(event, StateUpdated):
                self._show_state(event.state, event.raw_buttons, event.raw_status)
            elif isinstance(event, ColorApplied):
                self._note(f"Light bar set to {color_hex(event.rgb)} ({self.brightness}%).", GREEN)
            elif isinstance(event, WorkerError):
                self._note(event.message, RED)
        self.root.after(POLL_MS, self._poll_events)

    def _show_connected(self, subtitle: str) -> None:
        self.canvas.itemconfig(self.subtitle, text=subtitle)
        self.canvas.itemconfig(self.pill, fill=GREEN_BG)
        self.canvas.itemconfig(self.pill_dot, fill=GREEN)
        self.canvas.itemconfig(self.pill_text, text="Connected", fill=GREEN)

    def _show_disconnected(self, reason: str) -> None:
        self.canvas.itemconfig(self.subtitle, text=reason)
        self.canvas.itemconfig(self.pill, fill=RED_BG)
        self.canvas.itemconfig(self.pill_dot, fill=RED)
        self.canvas.itemconfig(self.pill_text, text="Disconnected", fill=RED)
        for item, text in (
            (self.battery_percent, "--"), (self.battery_level, ""), (self.charge_text, "--"),
            (self.charge_hint, ""), (self.raw_status, "--"), (self.raw_buttons, "--"),
            (self.pressed_text, "Pressed: -"),
        ):
            self.canvas.itemconfig(item, text=text)
        self._set_bar(self.battery_fill, self.battery_card_origin[0] + 24, 264, 0)
        self._paint_buttons(frozenset())
        self._paint_triggers(0, 0)
        for name in ("Left", "Right"):
            self._paint_stick(name, STICK_CENTER, False)

    def _show_state(self, state: ControllerState, raw_buttons: int, raw_status: int) -> None:
        c = self.canvas
        c.itemconfig(self.battery_percent, text=battery_headline(state))
        c.itemconfig(self.battery_level, text=level_caption(state))
        c.itemconfig(self.charge_text, text=charge_label(state))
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
        self.worker.stop()
        self.thread.join(timeout=1)
        self.root.destroy()


def run_gui() -> None:
    root = tk.Tk()
    MexaPadWindow(root)
    root.mainloop()
