"""Entry point: `python -m mexapad` opens the desktop window."""

import argparse
import queue
import sys

from mexapad.hid_source import (
    SUPPORTED_PRODUCTS,
    ControllerSession,
    find_controller,
    list_sony_devices,
)
from mexapad.lightbar import InvalidColorError, parse_hex_color
from mexapad.terminal_view import render
from mexapad.worker import (
    ColorApplied,
    ControllerWorker,
    Disconnected,
    StateUpdated,
    WorkerError,
)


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
    worker = ControllerWorker(events, list_sony_devices, ControllerSession)
    last_reason = None
    try:
        while True:
            worker.step()
            while not events.empty():
                event = events.get_nowait()
                if isinstance(event, StateUpdated):
                    print("\r" + render(event.state).ljust(80), end="", flush=True)
                    last_reason = None
                elif isinstance(event, Disconnected) and event.reason != last_reason:
                    print("\r" + event.reason.ljust(80), end="", flush=True)
                    last_reason = event.reason
                elif isinstance(event, (ColorApplied, WorkerError)):
                    pass
    except KeyboardInterrupt:
        print()
    finally:
        worker.stop()
        worker.run()  # closes the session; returns immediately once stopped


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.color is not None:
        set_color_once(args.color)
    elif args.terminal:
        run_terminal()
    else:
        from mexapad.gui import run_gui

        run_gui()


if __name__ == "__main__":
    main()
