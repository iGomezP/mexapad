import hid

from mexapad.ds4 import parse_report
from mexapad.hid_source import (
    SONY_VENDOR_ID,
    SUPPORTED_PRODUCTS,
    find_controller,
    read_reports,
)
from mexapad.terminal_view import render


def main() -> None:
    info = find_controller(hid.enumerate(SONY_VENDOR_ID))
    if info is None:
        raise SystemExit("No supported controller found.")

    print("Found:", SUPPORTED_PRODUCTS[info["product_id"]])
    try:
        for report in read_reports(info):
            line = render(parse_report(report))
            print("\r" + line.ljust(60), end="", flush=True)
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
