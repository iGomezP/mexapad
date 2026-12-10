"""Build DualShock 4 output reports that set the light bar color.

Layout follows the Linux hid-sony driver: USB uses report 0x05 (32 bytes);
Bluetooth uses report 0x11 (78 bytes) ending in a CRC-32 computed over the
0xA2 output header plus the first 74 bytes.
"""

import re
import zlib

Rgb = tuple[int, int, int]


class InvalidColorError(ValueError):
    pass


USB_OUTPUT_REPORT_ID = 0x05
USB_OUTPUT_LENGTH = 32
USB_FLAGS_INDEX = 1
USB_PAYLOAD_INDEX = 4

BT_OUTPUT_REPORT_ID = 0x11
BT_OUTPUT_LENGTH = 78
BT_HID_AND_CRC_FLAGS = 0xC0
BT_FLAGS_INDEX = 3
BT_PAYLOAD_INDEX = 6
BT_OUTPUT_HEADER = 0xA2
BT_CRC_INDEX = BT_OUTPUT_LENGTH - 4

ENABLE_RUMBLE_LED_FLASH = 0x07
RGB_OFFSET_IN_PAYLOAD = 2  # payload = rumble right, rumble left, R, G, B, flash on, flash off

HEX_COLOR = re.compile(r"#?([0-9a-fA-F]{6})")


def parse_hex_color(text: str) -> Rgb:
    match = HEX_COLOR.fullmatch(text.strip())
    if match is None:
        raise InvalidColorError(f"Invalid color {text!r}: expected RRGGBB, e.g. 7C5CFF")
    value = int(match.group(1), 16)
    return (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF


def _check_rgb(rgb: Rgb) -> None:
    if any(not 0 <= channel <= 255 for channel in rgb):
        raise InvalidColorError(f"Invalid color {rgb}: each channel must be 0-255")


NO_FLASH = (0, 0)


def _write_payload(
    report: bytearray, payload_index: int, rgb: Rgb, flash: tuple[int, int]
) -> None:
    start = payload_index + RGB_OFFSET_IN_PAYLOAD
    report[start : start + 3] = bytes(rgb)
    report[start + 3 : start + 5] = bytes(flash)  # on/off durations, ~10 ms units


def build_usb_report(rgb: Rgb, flash: tuple[int, int] = NO_FLASH) -> bytes:
    _check_rgb(rgb)
    report = bytearray(USB_OUTPUT_LENGTH)
    report[0] = USB_OUTPUT_REPORT_ID
    report[USB_FLAGS_INDEX] = ENABLE_RUMBLE_LED_FLASH
    _write_payload(report, USB_PAYLOAD_INDEX, rgb, flash)
    return bytes(report)


def build_bluetooth_report(rgb: Rgb, flash: tuple[int, int] = NO_FLASH) -> bytes:
    _check_rgb(rgb)
    report = bytearray(BT_OUTPUT_LENGTH)
    report[0] = BT_OUTPUT_REPORT_ID
    report[1] = BT_HID_AND_CRC_FLAGS
    report[BT_FLAGS_INDEX] = ENABLE_RUMBLE_LED_FLASH
    _write_payload(report, BT_PAYLOAD_INDEX, rgb, flash)
    crc = zlib.crc32(bytes([BT_OUTPUT_HEADER]) + report[:BT_CRC_INDEX])
    report[BT_CRC_INDEX:] = crc.to_bytes(4, "little")
    return bytes(report)


def apply_brightness(rgb: Rgb, percent: int) -> Rgb:
    """Dim a color. The DS4 has no brightness setting: intensity is the RGB values."""
    if not 0 <= percent <= 100:
        raise InvalidColorError(f"Invalid brightness {percent}: expected 0-100")
    red, green, blue = (round(channel * percent / 100) for channel in rgb)
    return red, green, blue
