"""Keep light bar colors distinct across connected controllers.

The controller never reports its current color, so this registry only knows
the colors MexaPad itself applied during this session.
"""

import math

from mexapad.lightbar import Rgb, apply_brightness

# A redmean distance under this value is hard to tell apart on a light bar.
MIN_DISTANCE = 100
# A light bar at full brightness drains the battery: start new colors dim.
DEFAULT_BRIGHTNESS = 10
OFF: Rgb = (0, 0, 0)

PLAYER_COLORS: list[Rgb] = [
    (0x7C, 0x5C, 0xFF),  # purple
    (0xFF, 0x3B, 0x3B),  # red
    (0x3D, 0xDC, 0x84),  # green
    (0xFF, 0x9F, 0x1C),  # orange
    (0x22, 0xD3, 0xEE),  # cyan
    (0xFF, 0x4F, 0xD8),  # pink
    (0xFF, 0xFF, 0xFF),  # white
]


class ColorConflictError(ValueError):
    def __init__(self, other_key: str, other_rgb: Rgb) -> None:
        super().__init__(f"Too close to the color of controller {other_key}")
        self.other_key = other_key
        self.other_rgb = other_rgb


def color_distance(a: Rgb, b: Rgb) -> float:
    """Approximate perceived difference ("redmean" weighted RGB distance)."""
    red_mean = (a[0] + b[0]) / 2
    d_red, d_green, d_blue = (a[i] - b[i] for i in range(3))
    return math.sqrt(
        (2 + red_mean / 256) * d_red**2
        + 4 * d_green**2
        + (2 + (255 - red_mean) / 256) * d_blue**2
    )


class ColorRegistry:
    def __init__(self) -> None:
        self._colors: dict[str, tuple[Rgb, int]] = {}

    def color_of(self, key: str) -> tuple[Rgb, int] | None:
        return self._colors.get(key)

    def assign_default(self, key: str, preferred: tuple[Rgb, int] | None = None) -> Rgb:
        if key in self._colors:
            return self._colors[key][0]
        if preferred is not None and self.used_by_others(key, preferred[0]) is None:
            self._colors[key] = preferred
            return preferred[0]
        for candidate in PLAYER_COLORS:
            if self.used_by_others(key, candidate) is None:
                self._colors[key] = (candidate, DEFAULT_BRIGHTNESS)
                return candidate
        fallback = PLAYER_COLORS[len(self._colors) % len(PLAYER_COLORS)]
        self._colors[key] = (fallback, DEFAULT_BRIGHTNESS)
        return fallback

    def set(self, key: str, rgb: Rgb, brightness: int) -> None:
        if not _is_off(rgb, brightness):
            other = self.used_by_others(key, rgb)
            if other is not None:
                raise ColorConflictError(other, self._colors[other][0])
        self._colors[key] = (rgb, brightness)

    def release(self, key: str) -> None:
        self._colors.pop(key, None)

    def used_by_others(self, key: str, rgb: Rgb) -> str | None:
        for other, (other_rgb, other_brightness) in self._colors.items():
            if other == key or _is_off(other_rgb, other_brightness):
                continue
            if color_distance(rgb, other_rgb) < MIN_DISTANCE:
                return other
        return None


def _is_off(rgb: Rgb, brightness: int) -> bool:
    return apply_brightness(rgb, brightness) == OFF
