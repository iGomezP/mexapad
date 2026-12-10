"""Hardware adapter: find a supported controller and talk to it over HID."""

from collections.abc import Iterator

import hid

from mexapad.lightbar import Rgb, build_bluetooth_report, build_usb_report

SONY_VENDOR_ID = 0x054C
SUPPORTED_PRODUCTS = {
    0x05C4: "DualShock 4 (v1)",
    0x09CC: "DualShock 4 (v2)",
    0x0BA0: "DualShock 4 USB Wireless Adapter",
}

HID_BUS_BLUETOOTH = 2
READ_LENGTH = 78
# Reading the calibration feature report switches a Bluetooth DS4 from its
# short basic reports (0x01) to full reports (0x11).
BT_CALIBRATION_FEATURE_REPORT = 0x05
BT_CALIBRATION_LENGTH = 41


def find_controller(devices: list[dict]) -> dict | None:
    for info in devices:
        if (
            info["vendor_id"] == SONY_VENDOR_ID
            and info["product_id"] in SUPPORTED_PRODUCTS
        ):
            return info
    return None


def list_sony_devices() -> list[dict]:
    return hid.enumerate(SONY_VENDOR_ID)


class ControllerSession:
    def __init__(self, info: dict) -> None:
        self.bluetooth = info.get("bus_type") == HID_BUS_BLUETOOTH
        self._device = hid.device()
        self._device.open_path(info["path"])
        if self.bluetooth:
            self._enable_full_reports()

    def _enable_full_reports(self) -> None:
        try:
            self._device.get_feature_report(
                BT_CALIBRATION_FEATURE_REPORT, BT_CALIBRATION_LENGTH
            )
        except OSError:
            pass  # Already in full mode, or the stack refuses: reads still work.

    def read(self, timeout_ms: int) -> list[int]:
        return self._device.read(READ_LENGTH, timeout_ms)

    def set_lightbar(self, rgb: Rgb) -> None:
        report = build_bluetooth_report(rgb) if self.bluetooth else build_usb_report(rgb)
        written = self._device.write(report)
        if written < 0:
            raise OSError(self._device.error() or "HID write failed")

    def close(self) -> None:
        self._device.close()


def read_reports(info: dict) -> Iterator[list[int]]:
    session = ControllerSession(info)
    try:
        while True:
            report = session.read(timeout_ms=0)
            if report:
                yield report
    finally:
        session.close()
