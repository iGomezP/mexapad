"""Group HID interfaces into physical controllers.

A controller plugged in by cable while paired over Bluetooth shows up twice
(one USB and one Bluetooth interface). Both share the controller's MAC, so
the MAC is the identity; without it, the HID path is used.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

SONY_VENDOR_ID = 0x054C
HID_BUS_USB = 1
HID_BUS_BLUETOOTH = 2


class Generation(Enum):
    PS4 = "PS4 · DualShock 4"
    PS5 = "PS5 · DualSense"


@dataclass(frozen=True)
class Product:
    model: str
    generation: Generation
    supported: bool


PRODUCTS = {
    0x05C4: Product("DualShock 4 (v1)", Generation.PS4, True),
    0x09CC: Product("DualShock 4 (v2)", Generation.PS4, True),
    0x0BA0: Product("DualShock 4 USB Wireless Adapter", Generation.PS4, True),
    0x0CE6: Product("DualSense", Generation.PS5, False),
    0x0DF2: Product("DualSense Edge", Generation.PS5, False),
}

# Feature reports that return the MAC over USB (little-endian, from byte 1).
USB_MAC_FEATURE_REPORTS = {
    Generation.PS4: (0x81, 7),
    Generation.PS5: (0x09, 20),
}

_MAC_DIGITS = re.compile(r"[0-9a-fA-F]{12}")


def normalize_mac(text: str) -> str | None:
    digits = re.sub(r"[:\-]", "", text.strip())
    if not _MAC_DIGITS.fullmatch(digits):
        return None
    digits = digits.lower()
    return ":".join(digits[i : i + 2] for i in range(0, 12, 2))


def mac_from_feature_report(report: list[int]) -> str | None:
    if len(report) < 7:
        return None
    return ":".join(f"{byte:02x}" for byte in reversed(report[1:7]))


@dataclass(frozen=True)
class DiscoveredController:
    key: str
    mac: str | None
    product_id: int
    usb: dict | None
    bluetooth: dict | None

    @property
    def product(self) -> Product:
        return PRODUCTS[self.product_id]

    @property
    def model(self) -> str:
        return self.product.model

    @property
    def generation(self) -> Generation:
        return self.product.generation

    @property
    def supported(self) -> bool:
        return self.product.supported

    @property
    def connection(self) -> str:
        names = [name for name, info in (("USB", self.usb), ("Bluetooth", self.bluetooth)) if info]
        return " + ".join(names)

    @property
    def preferred(self) -> dict:
        """Bluetooth survives unplugging the cable, so read from it when present."""
        interface = self.bluetooth or self.usb
        assert interface is not None
        return interface


def _identity(info: dict, read_usb_mac: Callable[[dict], str | None]) -> str | None:
    if info.get("bus_type") == HID_BUS_BLUETOOTH:
        return normalize_mac(info.get("serial_number") or "")
    try:
        mac = read_usb_mac(info)
    except OSError:
        return None
    return normalize_mac(mac) if mac else None


def discover(
    devices: list[dict], read_usb_mac: Callable[[dict], str | None]
) -> list[DiscoveredController]:
    found: dict[str, DiscoveredController] = {}
    for info in devices:
        if info.get("vendor_id") != SONY_VENDOR_ID or info.get("product_id") not in PRODUCTS:
            continue
        mac = _identity(info, read_usb_mac)
        key = mac or bytes(info["path"]).decode(errors="replace")
        current = found.get(key) or DiscoveredController(key, mac, info["product_id"], None, None)
        if info.get("bus_type") == HID_BUS_BLUETOOTH:
            current = DiscoveredController(key, mac, current.product_id, current.usb, info)
        else:
            current = DiscoveredController(key, mac, current.product_id, info, current.bluetooth)
        found[key] = current
    return list(found.values())
