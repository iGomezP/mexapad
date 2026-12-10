from mexapad.hid_source import find_controller

SONY = 0x054C


def device(product_id):
    return {"vendor_id": SONY, "product_id": product_id, "path": b"fake-path"}


def test_no_devices_returns_none():
    assert find_controller([]) is None


def test_dualshock4_v1_is_found():
    ds4 = device(0x05C4)

    assert find_controller([ds4]) == ds4


def test_unsupported_sony_device_is_ignored():
    assert find_controller([device(0x0CE6)]) is None


def test_device_with_same_product_id_from_other_vendor_is_ignored():
    other_vendor = {"vendor_id": 0x1234, "product_id": 0x05C4, "path": b"fake_path"}

    assert find_controller([other_vendor]) is None
