"""Draw the 1280x640 social preview for the GitHub repository.

Same background and window capture as the Lab card (make_lab_image.py), laid
out for GitHub's 2:1 frame: name and tagline on the left, the window on the
right. Writes docs/media/social-preview.png. Run on Windows with Pillow:
    python tools/make_social_image.py
Upload it in GitHub: Settings > General > Social preview.
"""

import ctypes
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_lab_image as lab  # noqa: E402

OUT = ROOT / "docs" / "media" / "social-preview.png"
SIZE = (1280, 640)
TEXT, MUTED = (0xE8, 0xEA, 0xF0), (0xB8, 0xBC, 0xC8)
WINDOW_WIDTH = 760
WINDOW_LEFT = 470
RADIUS = 14
FONTS = Path("C:/Windows/Fonts")


def background() -> Image.Image:
    width, height = SIZE
    image = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / (height - 1)
        draw.line([(0, y), (width, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(lab.TOP, lab.BOTTOM)))
    glow = Image.new("L", SIZE, 0)
    ImageDraw.Draw(glow).ellipse((width * 0.35, -height * 0.4, width * 1.05, height * 0.6), fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    return Image.composite(Image.new("RGB", SIZE, lab.GLOW), image, glow)


def place_window(image: Image.Image, window: Image.Image) -> None:
    shot = window.resize(
        (WINDOW_WIDTH, round(window.height * WINDOW_WIDTH / window.width)), Image.Resampling.LANCZOS,
    )
    top = (SIZE[1] - shot.height) // 2
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, shot.width - 1, shot.height - 1), RADIUS, fill=255)
    shadow = Image.new("L", SIZE, 0)
    shadow.paste(mask, (WINDOW_LEFT, top + 18))
    shadow = shadow.filter(ImageFilter.GaussianBlur(30))
    image.paste(Image.composite(Image.new("RGB", SIZE, (6, 4, 12)), image, shadow.point(lambda v: v * 0.8)))
    border = Image.new("RGB", (shot.width + 4, shot.height + 4), lab.GLOW)
    border_mask = Image.new("L", border.size, 0)
    ImageDraw.Draw(border_mask).rounded_rectangle((0, 0, border.width - 1, border.height - 1), RADIUS + 2, fill=90)
    image.paste(border, (WINDOW_LEFT - 2, top - 2), border_mask)
    image.paste(shot, (WINDOW_LEFT, top), mask)


def write_text(image: Image.Image) -> None:
    draw = ImageDraw.Draw(image)
    bold, regular = FONTS / "segoeuib.ttf", FONTS / "segoeui.ttf"
    draw.text((64, 200), "MexaPad", font=ImageFont.truetype(str(bold), 76), fill=TEXT)
    lines = ["Battery, buttons, sticks", "and light bar for", "DualShock 4 on Windows."]
    for i, line in enumerate(lines):
        draw.text((66, 302 + i * 38), line, font=ImageFont.truetype(str(regular), 28), fill=MUTED)
    draw.text((66, 440), "A ZEVAKEN Lab project", font=ImageFont.truetype(str(bold), 22), fill=lab.GLOW)


def main() -> None:
    if sys.platform != "win32":
        sys.exit("Run this on Windows: it captures the real window from the screen.")
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    image = background()
    place_window(image, lab.capture())
    write_text(image)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUT, optimize=True)
    print(f"wrote docs/media/social-preview.png ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
