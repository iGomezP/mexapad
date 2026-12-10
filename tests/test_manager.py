import queue

from mexapad.colors import DEFAULT_BRIGHTNESS
from mexapad.lightbar import apply_brightness

from mexapad.manager import ControllerManager
from mexapad.worker import ControllerFound, ControllerLost

SONY = 0x054C


def bt(product_id, serial, path):
    return {"vendor_id": SONY, "product_id": product_id, "bus_type": 2,
            "path": path, "serial_number": serial}


def usb(product_id, path):
    return {"vendor_id": SONY, "product_id": product_id, "bus_type": 1,
            "path": path, "serial_number": ""}


class FakeWorker:
    def __init__(self, key, info):
        self.key, self.info = key, info
        self.finished = False
        self.stopped = False
        self.colors = []
        self.identified = []
        self.idle_timeout = 0
        self.glow = None

    def set_charging_glow(self, enabled):
        self.glow = enabled

    def set_idle_timeout(self, seconds):
        self.idle_timeout = seconds

    def stop(self):
        self.stopped = True

    def request_color(self, rgb):
        self.colors.append(rgb)

    def request_identify(self, rgb):
        self.identified.append(rgb)


class Harness:
    def __init__(self, devices, usb_macs=None, settings=None):
        self.devices = devices
        self.usb_macs = usb_macs or {}
        self.mac_reads = 0
        self.disconnected = []
        self.disconnect_error = None
        self.saved = []
        extra = {"settings": settings, "save_settings": self.saved.append} if settings else {}
        self.workers = []
        self.events = queue.Queue()
        self.manager = ControllerManager(
            self.events,
            enumerate_devices=lambda: self.devices,
            read_usb_mac=self.read_mac,
            make_worker=self.make_worker,
            start_worker=lambda worker: None,
            disconnect=self.disconnect,
            **extra,
        )

    def disconnect(self, mac):
        if self.disconnect_error:
            raise self.disconnect_error
        self.disconnected.append(mac)

    def read_mac(self, info):
        self.mac_reads += 1
        return self.usb_macs.get(info["path"])

    def make_worker(self, key, info, events):
        worker = FakeWorker(key, info)
        self.workers.append(worker)
        return worker

    def drain(self):
        items = []
        while not self.events.empty():
            items.append(self.events.get_nowait())
        return items


def test_new_controllers_are_announced_with_stable_names():
    h = Harness([bt(0x05C4, "111111111111", b"a"), bt(0x09CC, "222222222222", b"b")])

    h.manager.scan()

    found = h.drain()
    assert [(e.name, e.controller.key) for e in found] == [
        ("Controller 1", "11:11:11:11:11:11"),
        ("Controller 2", "22:22:22:22:22:22"),
    ]
    assert len(h.workers) == 2


def test_each_controller_gets_a_distinct_default_color_applied():
    h = Harness([bt(0x05C4, "111111111111", b"a"), bt(0x09CC, "222222222222", b"b")])

    h.manager.scan()

    first, second = (e.color for e in h.drain())
    assert first != second
    assert [worker.colors[0] for worker in h.workers] == [
        apply_brightness(first, DEFAULT_BRIGHTNESS),
        apply_brightness(second, DEFAULT_BRIGHTNESS),
    ]


def test_unchanged_scan_publishes_nothing_new():
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()
    h.drain()

    h.manager.scan()

    assert h.drain() == []
    assert len(h.workers) == 1


def test_plugging_the_cable_updates_the_connection_without_a_new_tab():
    h = Harness([bt(0x05C4, "111111111111", b"bt")], usb_macs={b"usb": "111111111111"})
    h.manager.scan()
    h.drain()

    h.devices = h.devices + [usb(0x05C4, b"usb")]
    h.manager.scan()

    [event] = h.drain()
    assert isinstance(event, ControllerFound)
    assert (event.name, event.controller.connection) == ("Controller 1", "USB + Bluetooth")
    assert len(h.workers) == 1


def test_usb_mac_is_read_once_per_interface():
    h = Harness([usb(0x05C4, b"usb")], usb_macs={b"usb": "111111111111"})

    h.manager.scan()
    h.manager.scan()

    assert h.mac_reads == 1


def test_removed_controller_is_lost_its_worker_stopped_and_color_freed():
    h = Harness([bt(0x05C4, "111111111111", b"a"), bt(0x05C4, "222222222222", b"b")])
    h.manager.scan()
    first_color = h.workers[0].colors[0]
    h.drain()

    h.devices = [h.devices[1]]
    h.manager.scan()
    assert h.drain() == [ControllerLost("11:11:11:11:11:11")]
    assert h.workers[0].stopped

    h.devices = [h.devices[0], bt(0x05C4, "333333333333", b"c")]
    h.manager.scan()
    assert h.workers[-1].colors[0] == first_color


def test_finished_worker_is_restarted_while_controller_is_present():
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()
    h.workers[0].finished = True

    h.manager.scan()

    assert len(h.workers) == 2


def test_dualsense_is_listed_without_a_worker():
    h = Harness([bt(0x0CE6, "444444444444", b"ds")])

    h.manager.scan()

    [event] = h.drain()
    assert event.controller.supported is False and event.color is None
    assert h.workers == []


def test_set_color_refuses_colors_used_by_another_controller():
    h = Harness([bt(0x05C4, "111111111111", b"a"), bt(0x05C4, "222222222222", b"b")])
    h.manager.scan()
    first_key = "11:11:11:11:11:11"
    second_color = h.drain()[1].color

    error = h.manager.set_color(first_key, second_color, 100)

    assert error == "Too close to Controller 2 ({})".format(
        "#{:02X}{:02X}{:02X}".format(*second_color)
    )
    assert h.workers[0].colors == [h.workers[0].colors[0]]


def test_set_color_applies_dimmed_color_when_free():
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()

    assert h.manager.set_color("11:11:11:11:11:11", (200, 100, 0), 50) is None
    assert h.workers[0].colors[-1] == (100, 50, 0)


def test_identify_uses_the_current_color():
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()
    h.manager.set_color("11:11:11:11:11:11", (200, 100, 0), 50)

    h.manager.identify("11:11:11:11:11:11")

    assert h.workers[0].identified == [(100, 50, 0)]


def test_controller_is_announced_before_its_worker_starts():
    order = []
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager._start_worker = lambda worker: order.append(("start", h.events.qsize()))

    h.manager.scan()

    assert order == [("start", 1)]


def test_connection_change_sends_the_color_again():
    # The controller turns its light bar off when the cable is plugged or unplugged.
    h = Harness([bt(0x05C4, "111111111111", b"bt")], usb_macs={b"usb": "111111111111"})
    h.manager.scan()
    h.manager.set_color("11:11:11:11:11:11", (200, 100, 0), 50)

    h.devices = h.devices + [usb(0x05C4, b"usb")]
    h.manager.scan()
    h.devices = h.devices[:1]
    h.manager.scan()

    assert h.workers[0].colors[-3:] == [(100, 50, 0)] * 3


UNPLUG = "Unplug the cable first: the controller stays on while it is plugged in."


def test_power_off_drops_the_bluetooth_link():
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()

    assert h.manager.power_off("11:11:11:11:11:11") is None
    assert h.disconnected == ["11:11:11:11:11:11"]


def test_power_off_refuses_while_on_cable():
    h = Harness(
        [bt(0x05C4, "111111111111", b"bt"), usb(0x05C4, b"usb")],
        usb_macs={b"usb": "111111111111"},
    )
    h.manager.scan()

    assert h.manager.power_off("11:11:11:11:11:11") == UNPLUG
    assert h.disconnected == []


def test_power_off_reports_bluetooth_errors():
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()
    h.disconnect_error = OSError("no radio")

    assert h.manager.power_off("11:11:11:11:11:11") == "Could not power off: no radio"


def test_idle_timeout_reaches_current_and_new_workers():
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()

    h.manager.set_idle_minutes(15)
    h.devices = h.devices + [bt(0x05C4, "222222222222", b"b")]
    h.manager.scan()

    assert [w.idle_timeout for w in h.workers] == [900, 900]


def make_saved(colors=None, idle=10):
    from mexapad.settings import Settings

    return Settings(colors=colors or {}, idle_minutes=idle)


def test_connected_controller_gets_its_remembered_color():
    h = Harness([bt(0x05C4, "111111111111", b"a")], settings=make_saved({"11:11:11:11:11:11": ((0, 0, 255), 50)}))

    h.manager.scan()

    assert h.workers[0].colors == [(0, 0, 128)]


def test_applied_colors_and_idle_minutes_are_saved():
    h = Harness([bt(0x05C4, "111111111111", b"a")], settings=make_saved())
    h.manager.scan()

    h.manager.set_color("11:11:11:11:11:11", (0, 0, 255), 50)
    h.manager.set_idle_minutes(30)

    assert h.saved[-1].colors == {"11:11:11:11:11:11": ((0, 0, 255), 50)}
    assert h.saved[-1].idle_minutes == 30


def test_idle_minutes_start_from_settings():
    h = Harness([bt(0x05C4, "111111111111", b"a")], settings=make_saved(idle=5))
    h.manager.scan()

    assert h.workers[0].idle_timeout == 300


def test_found_event_carries_the_assigned_brightness():
    h = Harness([bt(0x05C4, "111111111111", b"a")])

    h.manager.scan()

    assert h.drain()[0].brightness == DEFAULT_BRIGHTNESS


def test_charging_glow_reaches_current_and_new_workers_and_is_saved():
    h = Harness([bt(0x05C4, "111111111111", b"a")], settings=make_saved())
    h.manager.scan()
    assert h.workers[0].glow is True

    h.manager.set_charging_glow(False)
    h.devices = h.devices + [bt(0x05C4, "222222222222", b"b")]
    h.manager.scan()

    assert [w.glow for w in h.workers] == [False, False]
    assert h.saved[-1].charging_glow is False


def test_controllers_coming_and_going_are_logged_at_info(caplog):
    caplog.set_level("INFO", logger="mexapad")
    h = Harness([bt(0x05C4, "111111111111", b"a")])
    h.manager.scan()
    h.workers[0].finished = True
    h.manager.scan()
    h.devices = []
    h.manager.scan()

    infos = [r.getMessage() for r in caplog.records if r.levelname == "INFO"]
    assert any(m.startswith("11:11:11:11:11:11 found:") for m in infos)
    assert "11:11:11:11:11:11 reader stopped, reconnecting" in infos
    assert "11:11:11:11:11:11 lost" in infos
