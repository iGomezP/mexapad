import pytest

from mexapad.discovery import Generation, discover, mac_from_feature_report, normalize_mac

SONY = 0x054C
USB, BT = 1, 2
MAC = "1c:66:6d:cb:bb:c9"


def device(product_id, bus, path, serial=""):
    return {
        "vendor_id": SONY,
        "product_id": product_id,
        "bus_type": bus,
        "path": path,
        "serial_number": serial,
    }


def no_usb_mac(info):
    return None


@pytest.mark.parametrize("raw", ["1c666dcbbbc9", "1C:66:6D:CB:BB:C9", "1c-66-6d-cb-bb-c9"])
def test_normalize_mac_accepts_common_formats(raw):
    assert normalize_mac(raw) == MAC


@pytest.mark.parametrize("raw", ["", "not-a-mac", "1c666dcbbb"])
def test_normalize_mac_rejects_garbage(raw):
    assert normalize_mac(raw) is None


def test_mac_from_feature_report_reads_reversed_bytes():
    report = [0x81, 0xC9, 0xBB, 0xCB, 0x6D, 0x66, 0x1C]

    assert mac_from_feature_report(report) == MAC


def test_bluetooth_controller_is_keyed_by_its_mac():
    [found] = discover([device(0x05C4, BT, b"bt", "1c666dcbbbc9")], no_usb_mac)

    assert (found.key, found.mac, found.connection) == (MAC, MAC, "Bluetooth")
    assert (found.model, found.generation, found.supported) == (
        "DualShock 4 (v1)", Generation.PS4, True,
    )


def test_usb_and_bluetooth_of_same_controller_are_merged():
    devices = [
        device(0x05C4, USB, b"usb"),
        device(0x05C4, BT, b"bt", "1c666dcbbbc9"),
    ]

    [found] = discover(devices, lambda info: MAC)

    assert found.connection == "USB + Bluetooth"
    assert found.preferred["path"] == b"bt"


def test_two_controllers_stay_separate():
    devices = [
        device(0x05C4, BT, b"bt1", "1c666dcbbbc9"),
        device(0x09CC, BT, b"bt2", "aabbccddeeff"),
    ]

    found = discover(devices, no_usb_mac)

    assert [controller.key for controller in found] == [MAC, "aa:bb:cc:dd:ee:ff"]


def test_usb_controller_without_mac_falls_back_to_its_path():
    [found] = discover([device(0x05C4, USB, b"usb-path")], no_usb_mac)

    assert (found.key, found.mac, found.connection) == ("usb-path", None, "USB")


def test_mac_reader_errors_fall_back_to_path():
    def broken(info):
        raise OSError("feature report refused")

    [found] = discover([device(0x05C4, USB, b"usb-path")], broken)

    assert found.key == "usb-path"


def test_dualsense_is_listed_as_not_supported_yet():
    [found] = discover([device(0x0CE6, BT, b"ds", "4cb99b123456")], no_usb_mac)

    assert (found.model, found.generation, found.supported) == (
        "DualSense", Generation.PS5, False,
    )


def test_unknown_devices_are_ignored():
    other = {**device(0x05C4, BT, b"x"), "vendor_id": 0x1234}

    assert discover([other, device(0x0268, USB, b"ps3")], no_usb_mac) == []
