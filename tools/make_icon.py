"""Draw the MexaPad icon (a small gamepad on the accent color).

Run with Pillow installed (requirements-dev.txt):
    python tools/make_icon.py
Writes mexapad/assets/mexapad.png and mexapad/assets/mexapad.ico.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ACCENT = (0x7C, 0x5C, 0xFF)
ACCENT_DARK = (0x4B, 0x33, 0xC4)
WHITE = (0xFF, 0xFF, 0xFF)
SIZE = 1024  # draw big, then scale down for smooth edges
ASSETS = Path(__file__).resolve().parent.parent / "mexapad" / "assets"


def draw() -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), radius=230, fill=ACCENT)

    # Gamepad body: a wide bar plus two rounded grips.
    d.rounded_rectangle((150, 330, 874, 640), radius=150, fill=WHITE)
    d.ellipse((140, 420, 430, 830), fill=WHITE)
    d.ellipse((594, 420, 884, 830), fill=WHITE)
    # Light bar on top, the DualShock 4 signature.
    d.rounded_rectangle((372, 268, 652, 318), radius=25, fill=WHITE)

    # D-pad on the left.
    cx, cy, arm, half = 330, 500, 95, 34
    d.rounded_rectangle((cx - arm, cy - half, cx + arm, cy + half), radius=14, fill=ACCENT_DARK)
    d.rounded_rectangle((cx - half, cy - arm, cx + half, cy + arm), radius=14, fill=ACCENT_DARK)

    # Four face buttons on the right.
    bx, by, gap, r = 694, 500, 72, 34
    for dx, dy in ((0, -gap), (gap, 0), (0, gap), (-gap, 0)):
        d.ellipse((bx + dx - r, by + dy - r, bx + dx + r, by + dy + r), fill=ACCENT)
    return image


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    image = draw()
    image.resize((256, 256), Image.LANCZOS).save(ASSETS / "mexapad.png")
    image.save(
        ASSETS / "mexapad.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


if __name__ == "__main__":
    main()
