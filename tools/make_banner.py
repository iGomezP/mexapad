"""Draw the README banner (docs/banner.png).

Run on Windows with Pillow installed (requirements-dev.txt):
    python tools/make_banner.py
Uses the Bahnschrift and Segoe UI fonts that ship with Windows.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from make_icon import draw as draw_icon

WIDTH, HEIGHT = 1280, 420
BACKGROUND = (0x0E, 0x0F, 0x16)
ACCENT = (0x7C, 0x5C, 0xFF)
TEXT = (0xF4, 0xF4, 0xF8)
MUTED = (0xA0, 0xA3, 0xB8)
# The same player colors MexaPad hands out to new controllers.
LIGHT_BARS = [(0x7C, 0x5C, 0xFF), (0xEF, 0x44, 0x44), (0x3D, 0xDC, 0x84), (0x22, 0xD3, 0xEE)]
FONTS = Path("C:/Windows/Fonts")
OUT = Path(__file__).resolve().parent.parent / "docs" / "banner.png"


def font(name: str, size: int, variation: str | None = None) -> ImageFont.FreeTypeFont:
    face = ImageFont.truetype(str(FONTS / name), size)
    if variation:
        face.set_variation_by_name(variation)
    return face


def glow(image: Image.Image, box: tuple[int, int, int, int], color: tuple[int, int, int], blur: int) -> None:
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(box, fill=(*color, 150))
    image.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))


def draw() -> Image.Image:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (*BACKGROUND, 255))
    glow(image, (-120, -160, 520, 420), ACCENT, 120)
    glow(image, (900, 220, 1420, 620), (0x22, 0xD3, 0xEE), 140)

    icon = draw_icon().resize((210, 210), Image.LANCZOS)
    image.alpha_composite(icon, (90, 105))

    d = ImageDraw.Draw(image)
    d.text((350, 92), "MexaPad", font=font("bahnschrift.ttf", 104, "Bold"), fill=TEXT)
    d.text(
        (354, 218),
        "Battery, buttons and light bar for your DualShock 4.",
        font=font("segoeui.ttf", 34),
        fill=MUTED,
    )
    d.text(
        (354, 264),
        "No drivers. No emulation. Just plug, pair and play.",
        font=font("segoeuib.ttf", 34),
        fill=TEXT,
    )

    # A row of light bars, one per controller.
    for i, color in enumerate(LIGHT_BARS):
        x = 354 + i * 112
        bar = (x, 338, x + 92, 352)
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle(bar, radius=7, fill=(*color, 200))
        image.alpha_composite(layer.filter(ImageFilter.GaussianBlur(9)))
        ImageDraw.Draw(image).rounded_rectangle(bar, radius=7, fill=color)
    return image


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    draw().convert("RGB").save(OUT, optimize=True)


if __name__ == "__main__":
    main()
