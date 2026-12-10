"""Background loop that owns one controller's HID session and publishes events."""

import logging
import math
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from mexapad.discovery import DiscoveredController
from mexapad.ds4 import UnsupportedReportError, parse_report, raw_fields
from mexapad.idle import IdleTracker
from mexapad.lightbar import Rgb
from mexapad.state import ChargeStatus, ControllerState

log = logging.getLogger(__name__)

READ_TIMEOUT_MS = 100
NO_FLASH = (0, 0)
# Light on/off time in units of 10 ms: a quick blink that is easy to spot.
IDENTIFY_FLASH = (25, 25)
IDENTIFY_SECONDS = 2.0
# Charging glow: a slow orange pulse, like a PS4 charging a controller in rest mode.
GLOW_COLOR = (255, 96, 0)
GLOW_PERIOD_S = 3.0
GLOW_STEP_S = 0.1  # ten light bar writes per second at most
GLOW_MIN, GLOW_MAX = 0.05, 0.5


def glow_color(now: float) -> Rgb:
    wave = 0.5 - 0.5 * math.cos(2 * math.pi * now / GLOW_PERIOD_S)
    level = GLOW_MIN + (GLOW_MAX - GLOW_MIN) * wave
    r, g, b = GLOW_COLOR
    return (round(r * level), round(g * level), round(b * level))


class Session(Protocol):
    bluetooth: bool

    def read(self, timeout_ms: int) -> list[int]: ...
    def set_lightbar(self, rgb: Rgb, flash: tuple[int, int] = NO_FLASH) -> None: ...
    def close(self) -> None: ...


@dataclass(frozen=True)
class ControllerFound:
    """A controller appeared, or its connection changed (same key = same tab)."""

    controller: DiscoveredController
    name: str
    color: Rgb | None
    brightness: int = 100


@dataclass(frozen=True)
class ControllerLost:
    key: str


@dataclass(frozen=True)
class StateUpdated:
    key: str
    state: ControllerState
    raw_buttons: int
    raw_status: int


@dataclass(frozen=True)
class ColorApplied:
    key: str
    rgb: Rgb


@dataclass(frozen=True)
class IdleExpired:
    """The controller sat untouched for the configured time."""

    key: str


@dataclass(frozen=True)
class WorkerError:
    key: str
    message: str


class ControllerWorker:
    """Owns one HID interface. request_color, request_identify and stop are
    safe to call from other threads; everything else runs on the worker thread."""

    def __init__(
        self,
        key: str,
        info: dict,
        events: queue.Queue,
        open_session: Callable[[dict], Session],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.key = key
        self.info = info
        self.events = events
        self.finished = False
        self._open_session = open_session
        self._clock = clock
        self._commands: queue.Queue[tuple[str, Rgb]] = queue.Queue()
        self._stop = threading.Event()
        self._session: Session | None = None
        self._restore: tuple[float, Rgb] | None = None
        self._idle = IdleTracker(0)
        self._color: Rgb | None = None  # the last color the user applied
        self._charge: ChargeStatus | None = None
        self._glow_enabled = False
        self._glowing = False
        self._next_glow = 0.0

    def request_color(self, rgb: Rgb) -> None:
        self._commands.put(("color", rgb))

    def request_identify(self, rgb: Rgb) -> None:
        self._commands.put(("identify", rgb))

    def set_idle_timeout(self, seconds: float) -> None:
        self._idle.timeout_s = seconds  # a single float: safe across threads

    def set_charging_glow(self, enabled: bool) -> None:
        self._glow_enabled = enabled  # a single bool: safe across threads

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        try:
            while not self._stop.is_set() and not self.finished:
                self.step()
        finally:
            self._close_session()

    def step(self) -> None:
        if self.finished:
            return
        if self._session is None:
            self._connect()
            return
        self._apply_commands()
        self._read_once()

    def _connect(self) -> None:
        try:
            self._session = self._open_session(self.info)
            log.info("%s opened %s", self.key, self.info.get("path"))
        except OSError as error:
            log.warning("%s could not open: %s", self.key, error)
            self.events.put(WorkerError(self.key, f"Could not open the controller: {error}"))
            self.finished = True

    def _apply_commands(self) -> None:
        color: Rgb | None = None
        identify: Rgb | None = None
        while not self._commands.empty():
            kind, rgb = self._commands.get_nowait()
            if kind == "color":
                color = rgb  # only the newest color matters
            else:
                identify = rgb
        if color is not None:
            self._color = color
            if self._write(color, NO_FLASH):
                log.info("%s light bar set to %s", self.key, "#{:02X}{:02X}{:02X}".format(*color))
                self.events.put(ColorApplied(self.key, color))
            if self._restore is not None:
                self._restore = (self._restore[0], color)
        if identify is not None and self._write(identify, IDENTIFY_FLASH):
            self._restore = (self._clock() + IDENTIFY_SECONDS, color or identify)
        if self._restore is not None and self._clock() >= self._restore[0]:
            self._write(self._restore[1], NO_FLASH)
            self._restore = None

    def _write(self, rgb: Rgb, flash: tuple[int, int]) -> bool:
        assert self._session is not None
        log.debug("%s light bar %s flash %s", self.key, "#{:02X}{:02X}{:02X}".format(*rgb), flash)
        try:
            self._session.set_lightbar(rgb, flash)
        except OSError as error:
            log.warning("%s light bar write failed: %s", self.key, error)
            self.events.put(WorkerError(self.key, f"Could not set the light bar: {error}"))
            return False
        return True

    def _read_once(self) -> None:
        assert self._session is not None
        try:
            report = self._session.read(READ_TIMEOUT_MS)
        except OSError as error:
            log.warning("%s read failed, closing: %s", self.key, error)
            self._close_session()
            self.finished = True
            return
        if not report:
            return
        try:
            state = parse_report(report)
        except UnsupportedReportError:
            return
        buttons, status = raw_fields(report)
        self.events.put(StateUpdated(self.key, state, raw_buttons=buttons, raw_status=status))
        self._follow_charge(state)
        if self._idle.update(state, self._clock()):
            log.info("%s idle for %s s", self.key, self._idle.timeout_s)
            self.events.put(IdleExpired(self.key))

    def _follow_charge(self, state: ControllerState) -> None:
        status = state.charge_status
        changed = self._charge is not None and status is not self._charge
        self._charge = status
        if self._restore is not None:
            return  # Blink to find owns the light bar for now
        if self._glow_enabled and state.charging_below_full:
            now = self._clock()
            if not self._glowing or now >= self._next_glow:
                self._glowing = True
                self._next_glow = now + GLOW_STEP_S
                self._write(glow_color(now), NO_FLASH)
        elif self._glowing or changed:
            # The DS4 turns its light bar off when charging completes: set it again.
            self._glowing = False
            if self._color is not None:
                self._write(self._color, NO_FLASH)

    def _close_session(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
