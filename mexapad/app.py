"""Wire the real HID adapters into the controller manager."""

import queue

from mexapad import bluetooth
from mexapad.hid_source import ControllerSession, list_sony_devices, read_usb_mac
from mexapad.manager import ControllerManager
from mexapad.worker import ControllerWorker


def build_manager(events: queue.Queue) -> ControllerManager:
    return ControllerManager(
        events,
        enumerate_devices=list_sony_devices,
        read_usb_mac=read_usb_mac,
        make_worker=lambda key, info, events_: ControllerWorker(
            key, info, events_, ControllerSession
        ),
        disconnect=bluetooth.disconnect,
    )
