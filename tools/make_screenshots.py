"""Capture the README manual images (docs/manual/*.png) from the real window.

The window runs with simulated controllers, so no hardware is needed and the
images are the same on every run. Run on Windows with Pillow installed
(requirements-dev.txt), with nothing covering the top-left of the screen:
    python tools/make_screenshots.py
"""

import ctypes
import queue
import sys
import time
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mexapad import gui  # noqa: E402
from mexapad.manager import ControllerManager  # noqa: E402
from mexapad.settings import Settings  # noqa: E402
from mexapad.state import Button, ControllerState  # noqa: E402
from mexapad.worker import StateUpdated  # noqa: E402

OUT = ROOT / "docs" / "manual"
FONTS = Path("C:/Windows/Fonts")
ACCENT = (0x7C, 0x5C, 0xFF)
WHITE = (0xFF, 0xFF, 0xFF)
SONY = 0x054C
DS4_V1, DS4_V2 = 0x05C4, 0x09CC
MAC_1, MAC_2 = "1c666dcbbbc9", "401b5f552f56"
# Card boxes in window pixels (sidebar is 220 px wide, cards start at y 112).
SIDEBAR = gui.SIDEBAR_WIDTH
BATTERY_CARD = (SIDEBAR + 32, 112, SIDEBAR + 344, 532)
BUTTONS_CARD = (SIDEBAR + 364, 112, SIDEBAR + 676, 532)
LIGHT_CARD = (SIDEBAR + 696, 112, SIDEBAR + 1008, 532)
SETTINGS_BOX = (0, gui.HEIGHT - 318, SIDEBAR, gui.HEIGHT)


def bt(product_id: int, serial: str) -> dict:
    return {"vendor_id": SONY, "product_id": product_id, "bus_type": 2,
            "path": f"bt-{serial}".encode(), "serial_number": serial}


def usb(product_id: int, serial: str) -> dict:
    return {"vendor_id": SONY, "product_id": product_id, "bus_type": 1,
            "path": f"usb-{serial}".encode(), "serial_number": ""}


class StillWorker:
    """A worker that never talks to hardware: the script feeds states itself."""

    def __init__(self, key: str) -> None:
        self.key, self.finished = key, False

    def stop(self) -> None: ...
    def set_idle_timeout(self, seconds: float) -> None: ...
    def set_charging_glow(self, enabled: bool) -> None: ...
    def request_color(self, rgb: tuple[int, int, int]) -> None: ...
    def request_identify(self, rgb: tuple[int, int, int]) -> None: ...


@dataclass
class Scene:
    devices: list[dict]

    def factory(self) -> Callable[[queue.Queue], ControllerManager]:
        def build(events: queue.Queue) -> ControllerManager:
            settings = Settings(
                colors={
                    ":".join(MAC_1[i:i + 2] for i in range(0, 12, 2)): ((0x3D, 0xDC, 0x84), 40),
                    ":".join(MAC_2[i:i + 2] for i in range(0, 12, 2)): ((0xFF, 0x9F, 0x1C), 40),
                },
                idle_minutes=10,
                low_battery_percent=20,
            )
            return ControllerManager(
                events,
                enumerate_devices=lambda: self.devices,
                read_usb_mac=lambda info: MAC_1 if info["path"] == f"usb-{MAC_1}".encode() else MAC_2,
                make_worker=lambda key, info, events_: StillWorker(key),
                start_worker=lambda worker: None,
                disconnect=lambda mac: None,
                settings=settings,
                save_settings=lambda settings_: None,
            )
        return build


def state(level: int, cable: bool, pressed: frozenset[Button] | set[Button] = frozenset(), **sticks) -> ControllerState:
    return ControllerState(battery_level=level, is_charging=cable, pressed=frozenset(pressed), **sticks)


class Studio:
    """Opens the real window for one scene and grabs it from the screen."""

    def __init__(self, scene: Scene) -> None:
        self.root = tk.Tk()
        self.root.geometry("+0+0")
        self.root.attributes("-topmost", True)
        self.window = gui.MexaPadWindow(self.root, manager_factory=scene.factory())
        self.settle()

    def settle(self, rounds: int = 12) -> None:
        for _ in range(rounds):
            self.root.update()
            time.sleep(0.04)

    def key(self, name: str) -> str:
        return next(key for key, tab in self.window.tabs.items() if tab.name == name)

    def feed(self, name: str, controller_state: ControllerState, raw_buttons: int = 0x08) -> None:
        status = controller_state.battery_level | (0x10 if controller_state.is_charging else 0)
        self.window.events.put(StateUpdated(self.key(name), controller_state, raw_buttons, status))
        self.settle()

    def select(self, name: str) -> None:
        self.window._select_tab(self.key(name))
        self.settle()

    def grab(self) -> Image.Image:
        self.settle()
        x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
        return ImageGrab.grab((x, y, x + SIDEBAR + gui.WIDTH, y + gui.HEIGHT), all_screens=True)

    def close(self) -> None:
        self.root.destroy()


def badge(draw: ImageDraw.ImageDraw, x: int, y: int, number: int) -> None:
    radius = 15
    draw.ellipse((x - radius - 3, y - radius - 3, x + radius + 3, y + radius + 3), fill=WHITE)
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=ACCENT)
    face = ImageFont.truetype(str(FONTS / "segoeuib.ttf"), 18)
    draw.text((x, y - 1), str(number), font=face, fill=WHITE, anchor="mm")


def annotate(image: Image.Image, marks: list[tuple[int, int]], margin: int = 0) -> Image.Image:
    """Number the marks; with a margin, the badges sit in a strip on the right."""
    padded = Image.new("RGB", (image.width + margin, image.height), (0x0F, 0x11, 0x17))
    padded.paste(image, (0, 0))
    image = padded
    draw = ImageDraw.Draw(image)
    for number, (x, y) in enumerate(marks, start=1):
        badge(draw, x, y, number)
    return image


def side_by_side(images: list[Image.Image], gap: int = 16) -> Image.Image:
    width = sum(image.width for image in images) + gap * (len(images) - 1)
    sheet = Image.new("RGB", (width, max(image.height for image in images)), (0x0F, 0x11, 0x17))
    x = 0
    for image in images:
        sheet.paste(image, (x, 0))
        x += image.width + gap
    return sheet


def save(image: Image.Image, name: str) -> None:
    image.save(OUT / name, optimize=True)
    print(f"wrote docs/manual/{name} ({image.width}x{image.height})")


def main() -> None:
    if sys.platform != "win32":
        sys.exit("Run this on Windows: it captures the real window from the screen.")
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # 1 window pixel = 1 image pixel
    gui.show_toast = lambda title, body: None  # no real notifications while capturing
    OUT.mkdir(parents=True, exist_ok=True)

    # Controller 1 on Bluetooth only, Controller 2 charging on a cable.
    studio = Studio(Scene([bt(DS4_V1, MAC_1), bt(DS4_V2, MAC_2), usb(DS4_V2, MAC_2)]))
    studio.feed("Controller 2", state(6, cable=True))
    studio.select("Controller 1")
    studio.feed("Controller 1", state(
        6, cable=False, pressed={Button.CROSS, Button.R2},
        r2_analog=170, left_stick=(170, 96), right_stick=(128, 128),
    ), raw_buttons=0x28)
    window = studio.grab()
    save(annotate(window, [
        (205, 148), (SIDEBAR + 676, 30), (SIDEBAR + 330, 128), (SIDEBAR + 662, 128),
        (SIDEBAR + 994, 128), (SIDEBAR + 994, 568), (205, gui.HEIGHT - 288),
    ]), "window-tour.png")

    light = window.crop(LIGHT_CARD)
    right = light.width + 26
    save(annotate(light, [(right, 158), (right, 340 - 112), (right, 400 - 112), (right, 444 - 112)], margin=52),
         "light-bar.png")
    save(window.crop(SETTINGS_BOX), "settings.png")
    on_battery = window.crop(BATTERY_CARD)

    studio.select("Controller 2")
    charging = studio.grab().crop(BATTERY_CARD)
    glow = studio.grab().crop(LIGHT_CARD)
    studio.feed("Controller 2", state(11, cable=True))
    charged = studio.grab().crop(BATTERY_CARD)
    save(side_by_side([on_battery, charging, charged]), "battery-states.png")
    save(glow, "charging-glow.png")
    studio.close()

    # Every controller on a cable: the battery settings dim and explain why.
    studio = Studio(Scene([bt(DS4_V1, MAC_1), usb(DS4_V1, MAC_1)]))
    studio.feed("Controller 1", state(8, cable=True))
    save(studio.grab().crop(SETTINGS_BOX), "settings-on-cable.png")
    studio.close()


if __name__ == "__main__":
    main()
