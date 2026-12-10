"""Draw the 16:9 MexaPad image for the ZEVAKEN Lab cards on zevaken.com.

Captures the real window with simulated controllers (see make_screenshots.py)
and sets it on the Lab card background. Writes docs/media/lab-card.webp for
the website and lab-card.png for Penpot. Run on Windows with Pillow:
    python tools/make_lab_image.py
"""

import ctypes
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import make_screenshots as shots  # noqa: E402
from mexapad import gui  # noqa: E402
from mexapad.state import Button  # noqa: E402

OUT = ROOT / "docs" / "media"
SIZE = (1920, 1080)
# Lab card palette from the website design system (Penpot "05 — ZEVAKEN Lab").
TOP, BOTTOM = (0x24, 0x1A, 0x3D), (0x12, 0x0D, 0x1E)
GLOW = (0x7C, 0x5C, 0xFF)
WINDOW_WIDTH = 1440
WINDOW_TOP = 112
RADIUS = 18


def capture() -> Image.Image:
    gui.show_toast = lambda title, body: None
    studio = shots.Studio(shots.Scene([
        shots.bt(shots.DS4_V1, shots.MAC_1), shots.bt(shots.DS4_V2, shots.MAC_2), shots.usb(shots.DS4_V2, shots.MAC_2),
    ]))
    studio.feed("Controller 2", shots.state(7, cable=True))
    studio.select("Controller 1")
    studio.feed("Controller 1", shots.state(
        7, cable=False, pressed={Button.CROSS, Button.R2},
        r2_analog=190, left_stick=(176, 92), right_stick=(110, 150),
    ), raw_buttons=0x28)
    window = studio.grab()
    studio.close()
    return window.convert("RGB")


def background() -> Image.Image:
    width, height = SIZE
    image = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / (height - 1)
        draw.line([(0, y), (width, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
    glow = Image.new("L", SIZE, 0)
    ImageDraw.Draw(glow).ellipse((width * 0.2, -height * 0.35, width * 0.8, height * 0.55), fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(Image.new("RGB", SIZE, GLOW), image, glow)


def compose(window: Image.Image) -> Image.Image:
    image = background()
    scale = WINDOW_WIDTH / window.width
    shot = window.resize((WINDOW_WIDTH, round(window.height * scale)), Image.Resampling.LANCZOS)
    left = (SIZE[0] - shot.width) // 2

    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, shot.width - 1, shot.height - 1), RADIUS, fill=255)
    shadow = Image.new("L", SIZE, 0)
    shadow.paste(mask, (left, WINDOW_TOP + 24))
    shadow = shadow.filter(ImageFilter.GaussianBlur(40))
    image = Image.composite(Image.new("RGB", SIZE, (6, 4, 12)), image, shadow.point(lambda v: v * 0.8))

    border = Image.new("RGB", (shot.width + 4, shot.height + 4), GLOW)
    border_mask = Image.new("L", border.size, 0)
    ImageDraw.Draw(border_mask).rounded_rectangle(
        (0, 0, border.width - 1, border.height - 1), RADIUS + 2, fill=90,
    )
    image.paste(border, (left - 2, WINDOW_TOP - 2), border_mask)
    image.paste(shot, (left, WINDOW_TOP), mask)
    return image


def main() -> None:
    if sys.platform != "win32":
        sys.exit("Run this on Windows: it captures the real window from the screen.")
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    OUT.mkdir(parents=True, exist_ok=True)
    image = compose(capture())
    image.save(OUT / "lab-card.webp", "WEBP", quality=86, method=6)
    image.save(OUT / "lab-card.png", optimize=True)
    for name in ("lab-card.webp", "lab-card.png"):
        print(f"wrote docs/media/{name} ({(OUT / name).stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
