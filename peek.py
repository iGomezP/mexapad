import hid

SONY_VENDOR_ID = 0x054C
SUPPORTED_PRODUCTS = {
    0x05C4: "DualShock 4 (v1)",
    0x09CC: "DualShock 4 (v2)",
    0x0BA0: "DualShock 4 USB Wireless Adapter",
}


def find_controller():
    for info in hid.enumerate(SONY_VENDOR_ID):
        if info["product_id"] in SUPPORTED_PRODUCTS:
            return info
    return None


info = find_controller()
if info is None:
    raise SystemExit("No supported controller found.")

print("Found:", SUPPORTED_PRODUCTS[info["product_id"]])
device = hid.device()
device.open_path(info["path"])

for _ in range(5):
    report = device.read(78)
    print(
        len(report),
        " ".join(f"{b:02x}" for b in report[:16]),
        "| byte32:",
        f"{report[32]:02x}",
    )

device.close()
