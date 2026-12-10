import zlib

import pytest

from mexapad.lightbar import (
    apply_brightness,
    InvalidColorError,
    build_bluetooth_report,
    build_usb_report,
    parse_hex_color,
)

CRC32_RESIDUE = 0x2144DF1C  # CRC-32 of any message followed by its own little-endian CRC
BT_OUTPUT_HEADER = 0xA2


def test_usb_report_sets_led_flag_and_rgb():
    report = build_usb_report((0x7C, 0x5C, 0xFF))

    assert len(report) == 32
    assert report[0] == 0x05
    assert report[1] & 0x02
    assert report[6:9] == bytes([0x7C, 0x5C, 0xFF])


def test_bluetooth_report_sets_led_flag_and_rgb():
    report = build_bluetooth_report((0x7C, 0x5C, 0xFF))

    assert len(report) == 78
    assert report[0] == 0x11
    assert report[3] & 0x02
    assert report[8:11] == bytes([0x7C, 0x5C, 0xFF])


def test_bluetooth_report_carries_valid_crc():
    report = build_bluetooth_report((1, 2, 3))

    assert zlib.crc32(bytes([BT_OUTPUT_HEADER]) + report) == CRC32_RESIDUE


def test_bluetooth_crc_changes_with_color():
    assert build_bluetooth_report((1, 2, 3))[74:] != build_bluetooth_report((3, 2, 1))[74:]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("7C5CFF", (0x7C, 0x5C, 0xFF)),
        ("#7c5cff", (0x7C, 0x5C, 0xFF)),
        (" #000000 ", (0, 0, 0)),
    ],
)
def test_parse_hex_color(text, expected):
    assert parse_hex_color(text) == expected


@pytest.mark.parametrize("text", ["", "#12345", "GGGGGG", "#1234567"])
def test_parse_hex_color_rejects_invalid_input(text):
    with pytest.raises(InvalidColorError, match="RRGGBB"):
        parse_hex_color(text)


@pytest.mark.parametrize("bad", [(-1, 0, 0), (0, 256, 0)])
def test_reports_reject_out_of_range_channels(bad):
    with pytest.raises(InvalidColorError, match="0-255"):
        build_usb_report(bad)


@pytest.mark.parametrize(
    ("rgb", "percent", "expected"),
    [
        ((0x7C, 0x5C, 0xFF), 100, (0x7C, 0x5C, 0xFF)),
        ((0x7C, 0x5C, 0xFF), 0, (0, 0, 0)),
        ((200, 100, 255), 50, (100, 50, 128)),
        ((255, 255, 255), 10, (26, 26, 26)),
    ],
)
def test_apply_brightness_scales_each_channel(rgb, percent, expected):
    assert apply_brightness(rgb, percent) == expected


@pytest.mark.parametrize("percent", [-1, 101])
def test_apply_brightness_rejects_out_of_range_percent(percent):
    with pytest.raises(InvalidColorError, match="0-100"):
        apply_brightness((1, 2, 3), percent)


def test_usb_report_carries_flash_timing():
    report = build_usb_report((1, 2, 3), flash=(0x20, 0x10))

    assert report[9:11] == bytes([0x20, 0x10])


def test_bluetooth_report_carries_flash_timing_and_valid_crc():
    report = build_bluetooth_report((1, 2, 3), flash=(0x20, 0x10))

    assert report[11:13] == bytes([0x20, 0x10])
    assert zlib.crc32(bytes([BT_OUTPUT_HEADER]) + report) == CRC32_RESIDUE
