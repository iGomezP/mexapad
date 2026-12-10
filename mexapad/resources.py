"""Files that ship inside the package (drawn by tools/make_icon.py)."""

from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
ICON_ICO = ASSETS / "mexapad.ico"
ICON_PNG = ASSETS / "mexapad.png"
# Groups the window under MexaPad in the taskbar instead of under Python.
APP_USER_MODEL_ID = "Zevaken.MexaPad"
