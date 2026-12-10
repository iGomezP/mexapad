"""Background loop that owns the HID session and publishes events to the UI."""

import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from mexapad.ds4 import UnsupportedReportError, parse_report, raw_fields
from mexapad.hid_source import SUPPORTED_PRODUCTS, find_controller
from mexapad.lightbar import Rgb
from mexapad.state import ControllerState

READ_TIMEOUT_MS = 100
RECONNECT_DELAY_S = 1.0


class Session(Protocol):
    bluetooth: bool

    def read(self, timeout_ms: int) -> list[int]: ...
    def set_lightbar(self, rgb: Rgb) -> None: ...
    def close(self) -> None: ...


@dataclass(frozen=True)
class Connected:
    model: str
    bluetooth: bool


@dataclass(frozen=True)
class Disconnected:
    reason: str


@dataclass(frozen=True)
class StateUpdated:
    state: ControllerState
    raw_buttons: int
    raw_status: int


@dataclass(frozen=True)
class ColorApplied:
    rgb: Rgb


@dataclass(frozen=True)
class WorkerError:
    message: str


class ControllerWorker:
    """Runs one HID session at a time; every method runs on the worker thread
    except request_color and stop, which only touch thread-safe queues/events."""

    def __init__(
        self,
        events: queue.Queue,
        enumerate_devices: Callable[[], list[dict]],
        open_session: Callable[[dict], Session],
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.events = events
        self._enumerate_devices = enumerate_devices
        self._open_session = open_session
        self._sleep = sleep
        self._commands: queue.Queue[Rgb] = queue.Queue()
        self._stop = threading.Event()
        self._session: Session | None = None

    def request_color(self, rgb: Rgb) -> None:
        self._commands.put(rgb)

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        try:
            while not self._stop.is_set():
                self.step()
        finally:
            self._close_session()

    def step(self) -> None:
        if self._session is None:
            self._connect()
            return
        self._apply_pending_colors()
        self._read_once()

    def _connect(self) -> None:
        info = find_controller(self._enumerate_devices())
        if info is None:
            self.events.put(Disconnected("No supported controller found."))
            self._sleep(RECONNECT_DELAY_S)
            return
        try:
            session = self._open_session(info)
        except OSError as error:
            self.events.put(Disconnected(f"Could not open the controller: {error}"))
            self._sleep(RECONNECT_DELAY_S)
            return
        self._session = session
        self.events.put(
            Connected(
                model=SUPPORTED_PRODUCTS[info["product_id"]],
                bluetooth=session.bluetooth,
            )
        )

    def _apply_pending_colors(self) -> None:
        assert self._session is not None
        latest: Rgb | None = None
        while not self._commands.empty():
            latest = self._commands.get_nowait()  # only the newest color matters
        if latest is None:
            return
        try:
            self._session.set_lightbar(latest)
        except OSError as error:
            self.events.put(WorkerError(f"Could not set the light bar: {error}"))
        else:
            self.events.put(ColorApplied(latest))

    def _read_once(self) -> None:
        assert self._session is not None
        try:
            report = self._session.read(READ_TIMEOUT_MS)
        except OSError:
            self._close_session()
            self.events.put(Disconnected("Controller disconnected."))
            return
        if not report:
            return
        try:
            state = parse_report(report)
        except UnsupportedReportError:
            return
        buttons, status = raw_fields(report)
        self.events.put(StateUpdated(state, raw_buttons=buttons, raw_status=status))

    def _close_session(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
