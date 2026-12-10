"""Entry point: `python -m mexapad` opens the desktop window."""

import argparse
import logging
import queue
import sys
import time

from mexapad.app import build_manager
from mexapad.hid_source import (
    SUPPORTED_PRODUCTS,
    ControllerSession,
    find_controller,
    list_sony_devices,
)
from mexapad.lightbar import InvalidColorError, parse_hex_color
from mexapad.settings import default_path
from mexapad.terminal_view import render
from mexapad.worker import ControllerFound, ControllerLost, StateUpdated

SCAN_INTERVAL_S = 1.5


def _color(text: str) -> tuple[int, int, int]:
    try:
        return parse_hex_color(text)
    except InvalidColorError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="mexapad",
        description="Battery, buttons and light bar for DualShock 4 controllers.",
    )
    parser.add_argument(
        "--terminal",
        action="store_true",
        help="show the live state in the terminal instead of the desktop window",
    )
    parser.add_argument(
        "--color",
        type=_color,
        metavar="RRGGBB",
        help="set the light bar color (e.g. 7C5CFF) and exit",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="log connections and every light bar write to debug.log next to settings.json",
    )
    return parser.parse_args(argv)


def set_color_once(rgb: tuple[int, int, int]) -> None:
    info = find_controller(list_sony_devices())
    if info is None:
        raise SystemExit("No supported controller found.")
    session = ControllerSession(info)
    try:
        session.set_lightbar(rgb)
    finally:
        session.close()
    print(f"Light bar set on {SUPPORTED_PRODUCTS[info['product_id']]}.")


def run_terminal() -> None:
    events: queue.Queue = queue.Queue()
    manager = build_manager(events)
    lines: dict[str, str] = {}
    try:
        while True:
            manager.scan()
            deadline = time.monotonic() + SCAN_INTERVAL_S
            while time.monotonic() < deadline:
                try:
                    event = events.get(timeout=0.1)
                except queue.Empty:
                    continue
                if isinstance(event, ControllerFound):
                    lines[event.controller.key] = f"{event.name}: {event.controller.connection}"
                elif isinstance(event, ControllerLost):
                    lines.pop(event.key, None)
                elif isinstance(event, StateUpdated):
                    name = manager.name_of(event.key)
                    lines[event.key] = f"{name}: {render(event.state)}"
                else:
                    continue
                text = " · ".join(lines.values()) or "No supported controller found."
                print("\r" + text.ljust(100), end="", flush=True)
    except KeyboardInterrupt:
        print()
    finally:
        manager.stop_all()


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.debug:
        log_path = default_path().with_name("debug.log")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=log_path, level=logging.DEBUG,
            format="%(asctime)s %(threadName)s %(name)s %(message)s",
        )
        print(f"Logging to {log_path}")
    if args.color is not None:
        set_color_once(args.color)
    elif args.terminal:
        run_terminal()
    else:
        from mexapad.gui import run_gui

        run_gui()


if __name__ == "__main__":
    main()
