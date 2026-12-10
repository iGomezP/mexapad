"""Battery notifications: low battery once per discharge, full once per charge."""

import os
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from mexapad.resources import APP_USER_MODEL_ID, ICON_PNG
from mexapad.state import ChargeStatus, ControllerState

LOW_BATTERY_PERCENT = 20
# Show toasts as Windows PowerShell: an app id every Windows install knows.
POWERSHELL_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
# The installer adds this shortcut with MexaPad's app id: then toasts name MexaPad.
SHORTCUT_NAME = "MexaPad.lnk"


def start_menu_programs() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def toast_app_id(programs: Path | None = None) -> str:
    """MexaPad's own app id once installed; Windows PowerShell's before that."""
    folder = start_menu_programs() if programs is None else programs
    return APP_USER_MODEL_ID if (folder / SHORTCUT_NAME).is_file() else POWERSHELL_APP_ID


class LowBatteryWatch:
    def __init__(self, threshold: int = LOW_BATTERY_PERCENT) -> None:
        self.threshold = threshold
        self._warned: set[str] = set()

    def check(self, key: str, state: ControllerState) -> bool:
        """True the first time a controller on battery reaches the threshold.
        A threshold of 0 turns the warning off."""
        if state.is_charging or self.threshold <= 0:
            self._warned.discard(key)
            return False
        if state.battery_percent > self.threshold or key in self._warned:
            return False
        self._warned.add(key)
        return True

    def forget(self, key: str) -> None:
        self._warned.discard(key)


class FullChargeWatch:
    """Announce once when a charging controller reaches 100% on its cable."""

    def __init__(self) -> None:
        self._below_full: dict[str, bool] = {}

    def check(self, key: str, state: ControllerState) -> bool:
        before = self._below_full.get(key, False)
        self._below_full[key] = state.charging_below_full
        on_cable = state.charge_status is not ChargeStatus.ON_BATTERY
        return before and on_cable and not state.charging_below_full

    def forget(self, key: str) -> None:
        self._below_full.pop(key, None)


def toast_script(title: str, body: str, icon: Path | None = None, app_id: str = POWERSHELL_APP_ID) -> str:
    def text(value: str) -> str:
        return escape(value).replace("'", "''")  # XML first, then PowerShell quotes

    logo = f'<image placement="appLogoOverride" src="{text(icon.as_uri())}"/>' if icon else ""
    xml = (
        "<toast><visual><binding template=\"ToastGeneric\">"
        f"<text>{text(title)}</text><text>{text(body)}</text>{logo}"
        "</binding></visual></toast>"
    )
    return (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null;"
        "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument;"
        f"$xml.LoadXml('{xml}');"
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml);"
        f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{app_id}').Show($toast)"
    )


def show_toast(title: str, body: str) -> None:
    """Fire-and-forget Windows notification; silently skipped elsewhere."""
    if sys.platform != "win32":
        return
    try:
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", toast_script(title, body, ICON_PNG, toast_app_id())],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except OSError:
        pass  # a missed notification must never break the window
