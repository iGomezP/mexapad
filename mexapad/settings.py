"""Preferences kept between sessions, in a small JSON file."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from mexapad.lightbar import InvalidColorError, Rgb, parse_hex_color
from mexapad.view_model import color_hex

DEFAULT_IDLE_MINUTES = 10
# The DS4 reports charge in 10% steps; on battery the lowest reading is 10%.
LOW_BATTERY_CHOICES = (0, 30, 20, 10)  # 0 = off
DEFAULT_LOW_BATTERY_PERCENT = 20


@dataclass
class Settings:
    # MAC -> (color, brightness). Only MACs: HID paths change between sessions.
    colors: dict[str, tuple[Rgb, int]] = field(default_factory=dict)
    idle_minutes: int = DEFAULT_IDLE_MINUTES
    low_battery_blink: bool = True
    low_battery_percent: int = DEFAULT_LOW_BATTERY_PERCENT
    charging_glow: bool = True
    notify_full: bool = True
    check_updates: bool = True


def default_path() -> Path:
    base = os.environ.get("APPDATA")
    root = Path(base) / "MexaPad" if base else Path.home() / ".config" / "mexapad"
    return root / "settings.json"


def load_settings(path: Path) -> Settings:
    """Read settings; anything missing or broken falls back to its default."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    settings = Settings()
    for mac, entry in (raw.get("colors") or {}).items():
        try:
            rgb = parse_hex_color(entry["rgb"])
            brightness = int(entry["brightness"])
        except (InvalidColorError, KeyError, TypeError, ValueError):
            continue
        if 0 <= brightness <= 100:
            settings.colors[mac] = (rgb, brightness)
    idle = raw.get("idle_minutes")
    if isinstance(idle, int) and idle >= 0:
        settings.idle_minutes = idle
    percent = raw.get("low_battery_percent")
    if percent in LOW_BATTERY_CHOICES and isinstance(percent, int):
        settings.low_battery_percent = percent
    for name in ("low_battery_blink", "charging_glow", "notify_full", "check_updates"):
        value = raw.get(name)
        if isinstance(value, bool):
            setattr(settings, name, value)
    return settings


def save_settings(path: Path, settings: Settings) -> None:
    data = {
        "colors": {
            mac: {"rgb": color_hex(rgb).lstrip("#"), "brightness": brightness}
            for mac, (rgb, brightness) in settings.colors.items()
        },
        "idle_minutes": settings.idle_minutes,
        "low_battery_blink": settings.low_battery_blink,
        "low_battery_percent": settings.low_battery_percent,
        "charging_glow": settings.charging_glow,
        "notify_full": settings.notify_full,
        "check_updates": settings.check_updates,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)  # never leave a half-written file behind
