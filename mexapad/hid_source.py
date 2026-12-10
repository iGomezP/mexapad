from collections.abc import Iterator

import hid

SONY_VENDOR_ID = 0x054C
SUPPORTED_PRODUCTS = {
    0x05C4: "DualShock 4 (v1)",
    0x09CC: "DualShock 4 (v2)",
    0x0BA0: "DualShock 4 USB Wireless Adapter",
}


def find_controller(devices: list[dict]) -> dict | None:
    for info in devices:
        if (
            info["vendor_id"] == SONY_VENDOR_ID
            and info["product_id"] in SUPPORTED_PRODUCTS
        ):
            return info
    return None

def read_reports(info: dict) -> Iterator[list[int]]:
    device = hid.device()
    device.open_path(info["path"])
    try:
        while True:
            report = device.read(78)
            if report:
                yield report
    finally:
        device.close()