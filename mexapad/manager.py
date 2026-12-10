"""Track every connected controller: one worker and one color per controller.

scan() is meant to run on a single thread (the UI loop); workers run on
their own threads and only talk back through the events queue.
"""

import logging
import queue
import threading
from collections.abc import Callable
from typing import Protocol

from mexapad.colors import ColorConflictError, ColorRegistry
from mexapad.discovery import DiscoveredController, discover
from mexapad.lightbar import Rgb, apply_brightness
from mexapad.settings import Settings
from mexapad.view_model import color_hex
from mexapad.worker import ControllerFound, ControllerLost


log = logging.getLogger(__name__)


class Worker(Protocol):
    finished: bool

    def stop(self) -> None: ...
    def set_idle_timeout(self, seconds: float) -> None: ...
    def set_charging_glow(self, enabled: bool) -> None: ...
    def request_color(self, rgb: Rgb) -> None: ...
    def request_identify(self, rgb: Rgb) -> None: ...


def start_thread(worker: Worker) -> None:
    run = getattr(worker, "run")
    threading.Thread(target=run, daemon=True).start()


class ControllerManager:
    def __init__(
        self,
        events: queue.Queue,
        enumerate_devices: Callable[[], list[dict]],
        read_usb_mac: Callable[[dict], str | None],
        make_worker: Callable[[str, dict, queue.Queue], Worker],
        start_worker: Callable[[Worker], None] = start_thread,
        disconnect: Callable[[str], None] | None = None,
        settings: Settings | None = None,
        save_settings: Callable[[Settings], None] | None = None,
    ) -> None:
        self.events = events
        self._enumerate_devices = enumerate_devices
        self._read_usb_mac = read_usb_mac
        self._make_worker = make_worker
        self._start_worker = start_worker
        self._disconnect = disconnect
        self._mac_cache: dict[bytes, str | None] = {}
        self._controllers: dict[str, DiscoveredController] = {}
        self._workers: dict[str, Worker] = {}
        self._names: dict[str, str] = {}
        self.colors = ColorRegistry()
        self.settings = settings or Settings(idle_minutes=0)
        self._save_settings = save_settings

    def name_of(self, key: str) -> str:
        return self._names[key]

    def scan(self) -> None:
        devices = self._enumerate_devices()
        present_paths = {bytes(info["path"]) for info in devices}
        self._mac_cache = {p: m for p, m in self._mac_cache.items() if p in present_paths}
        found = {c.key: c for c in discover(devices, self._cached_usb_mac)}

        for key in [key for key in self._controllers if key not in found]:
            self._lose(key)
        for key, controller in found.items():
            previous = self._controllers.get(key)
            if previous is None:
                self._add(controller)
            elif previous != controller:
                self._update(previous, controller)
            elif key in self._workers and self._workers[key].finished:
                log.info("%s reader stopped, reconnecting", key)
                self._spawn(controller)

    def set_color(self, key: str, rgb: Rgb, brightness: int) -> str | None:
        """Apply a color, or return why it was refused."""
        problem = self.check_color(key, rgb, brightness)
        if problem is not None:
            return problem
        self.colors.set(key, rgb, brightness)
        self._remember(key, rgb, brightness)
        if key in self._workers:
            self._workers[key].request_color(apply_brightness(rgb, brightness))
        return None

    def check_color(self, key: str, rgb: Rgb, brightness: int) -> str | None:
        try:
            probe = ColorRegistry()
            for other in self._controllers:
                current = self.colors.color_of(other)
                if other != key and current is not None:
                    probe.set(other, *current)
            probe.set(key, rgb, brightness)
        except ColorConflictError as conflict:
            return f"Too close to {self._names[conflict.other_key]} ({color_hex(conflict.other_rgb)})"
        return None

    def used_colors(self, key: str) -> list[tuple[str, Rgb]]:
        """Colors other connected controllers use, with their names."""
        used = []
        for other in self._controllers:
            current = self.colors.color_of(other)
            if other != key and current is not None:
                used.append((self._names[other], current[0]))
        return used

    def identify(self, key: str) -> None:
        current = self.colors.color_of(key)
        if key not in self._workers or current is None:
            return
        rgb, brightness = current
        shown = apply_brightness(rgb, brightness) if brightness else rgb
        self._workers[key].request_identify(shown)

    @property
    def idle_minutes(self) -> int:
        return self.settings.idle_minutes

    def set_idle_minutes(self, minutes: int) -> None:
        """Power off Bluetooth controllers left alone this long; 0 turns it off."""
        log.info("auto power off set to %s min", minutes)
        self.settings.idle_minutes = minutes
        for worker in self._workers.values():
            worker.set_idle_timeout(minutes * 60)
        self.save_settings()

    def set_charging_glow(self, enabled: bool) -> None:
        """Pulse the light bar orange while a controller charges."""
        self.settings.charging_glow = enabled
        for worker in self._workers.values():
            worker.set_charging_glow(enabled)
        self.save_settings()

    def save_settings(self) -> None:
        if self._save_settings is None:
            return
        try:
            self._save_settings(self.settings)
        except OSError as error:
            log.warning("could not save settings: %s", error)  # never break the session
            return
        log.info("settings saved: %s", self.settings)

    def _remember(self, key: str, rgb: Rgb, brightness: int) -> None:
        mac = self._controllers[key].mac if key in self._controllers else None
        if mac is not None:
            self.settings.colors[mac] = (rgb, brightness)
            self.save_settings()

    def power_off(self, key: str) -> str | None:
        """Turn a Bluetooth controller off, or return why it cannot be."""
        controller = self._controllers.get(key)
        if controller is None:
            return "The controller is no longer connected."
        if controller.usb is not None:
            return "Unplug the cable first: the controller stays on while it is plugged in."
        if controller.mac is None or self._disconnect is None:
            return "Cannot power off: the controller's address is unknown."
        log.info("%s power off", key)
        try:
            self._disconnect(controller.mac)
        except OSError as error:
            log.warning("%s power off failed: %s", key, error)
            return f"Could not power off: {error}"
        return None

    def stop_all(self) -> None:
        for worker in self._workers.values():
            worker.stop()

    def _cached_usb_mac(self, info: dict) -> str | None:
        path = bytes(info["path"])
        if path not in self._mac_cache:
            try:
                self._mac_cache[path] = self._read_usb_mac(info)
            except OSError:
                self._mac_cache[path] = None
        return self._mac_cache[path]

    def _add(self, controller: DiscoveredController) -> None:
        key = controller.key
        self._controllers[key] = controller
        self._names[key] = self._free_name(key)
        remembered = self.settings.colors.get(controller.mac) if controller.mac else None
        color = self.colors.assign_default(key, remembered) if controller.supported else None
        # Announce first, so the UI knows the controller before its first state.
        current = self.colors.color_of(key)
        brightness = current[1] if current else 100
        log.info("%s found: %s, %s, color %s at %s%%", key, controller.model, controller.connection, color, brightness)
        self.events.put(ControllerFound(controller, self._names[key], color, brightness))
        if controller.supported:
            self._spawn(controller)

    def _update(self, previous: DiscoveredController, controller: DiscoveredController) -> None:
        key = controller.key
        self._controllers[key] = controller
        current = self.colors.color_of(key)
        color, brightness = current if current else (None, 100)
        log.info("%s changed: %s", key, controller.connection)
        self.events.put(ControllerFound(controller, self._names[key], color, brightness))
        if not controller.supported:
            return
        if previous.preferred != controller.preferred:
            self._spawn(controller)
        elif current is not None and key in self._workers:
            # Plugging or unplugging the cable turns the light bar off.
            self._workers[key].request_color(apply_brightness(*current))

    def _spawn(self, controller: DiscoveredController) -> None:
        key = controller.key
        if key in self._workers:
            self._workers[key].stop()
        worker = self._make_worker(key, controller.preferred, self.events)
        self._workers[key] = worker
        worker.set_idle_timeout(self.idle_minutes * 60)
        worker.set_charging_glow(self.settings.charging_glow)
        self._start_worker(worker)
        current = self.colors.color_of(key)
        if current is not None:
            worker.request_color(apply_brightness(*current))

    def _lose(self, key: str) -> None:
        log.info("%s lost", key)
        del self._controllers[key]
        worker = self._workers.pop(key, None)
        if worker is not None:
            worker.stop()
        self.colors.release(key)
        self.events.put(ControllerLost(key))

    def _free_name(self, key: str) -> str:
        taken = {self._names[other] for other in self._controllers if other != key}
        previous = self._names.get(key)
        if previous and previous not in taken:
            return previous
        number = 1
        while f"Controller {number}" in taken:
            number += 1
        return f"Controller {number}"
