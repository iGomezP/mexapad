import queue

from mexapad.worker import (
    ColorApplied,
    Connected,
    ControllerWorker,
    Disconnected,
    StateUpdated,
    WorkerError,
)

DS4 = {"vendor_id": 0x054C, "product_id": 0x05C4, "path": b"p", "bus_type": 2}


def bt_report(buttons=0x08, status=0x08):
    report = [0] * 78
    report[0] = 0x11
    report[7] = buttons
    report[32] = status
    return report


class FakeSession:
    def __init__(self, reports, fail_write=False):
        self.reports = list(reports)
        self.written = []
        self.closed = False
        self.fail_write = fail_write
        self.bluetooth = True

    def read(self, timeout_ms):
        if not self.reports:
            return []
        item = self.reports.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def set_lightbar(self, rgb):
        if self.fail_write:
            raise OSError("write failed")
        self.written.append(rgb)

    def close(self):
        self.closed = True


def make_worker(devices, session):
    events = queue.Queue()
    worker = ControllerWorker(
        events,
        enumerate_devices=lambda: devices,
        open_session=lambda info: session,
        sleep=lambda seconds: None,
    )
    return worker, events


def drain(events):
    items = []
    while not events.empty():
        items.append(events.get_nowait())
    return items


def test_no_controller_publishes_disconnected():
    worker, events = make_worker([], FakeSession([]))

    worker.step()

    assert drain(events) == [Disconnected("No supported controller found.")]


def test_connects_and_publishes_parsed_state():
    worker, events = make_worker([DS4], FakeSession([bt_report(buttons=0x28)]))

    worker.step()
    worker.step()

    connected, update = drain(events)
    assert connected == Connected(model="DualShock 4 (v1)", bluetooth=True)
    assert isinstance(update, StateUpdated)
    assert update.raw_buttons == 0x28 and update.raw_status == 0x08


def test_unsupported_reports_are_skipped():
    short = [0x01, 0, 0, 0, 0, 0x08]
    worker, events = make_worker([DS4], FakeSession([short, bt_report()]))

    worker.step()
    worker.step()
    worker.step()

    kinds = [type(event) for event in drain(events)]
    assert kinds == [Connected, StateUpdated]


def test_read_error_closes_session_and_reports_disconnect():
    session = FakeSession([OSError("device gone")])
    worker, events = make_worker([DS4], session)

    worker.step()
    worker.step()

    assert session.closed
    assert drain(events)[-1] == Disconnected("Controller disconnected.")


def test_color_command_is_written_and_confirmed():
    session = FakeSession([])
    worker, events = make_worker([DS4], session)

    worker.step()
    worker.request_color((1, 2, 3))
    worker.step()

    assert session.written == [(1, 2, 3)]
    assert ColorApplied((1, 2, 3)) in drain(events)


def test_color_write_failure_is_reported_without_disconnecting():
    session = FakeSession([], fail_write=True)
    worker, events = make_worker([DS4], session)

    worker.step()
    worker.request_color((1, 2, 3))
    worker.step()

    assert WorkerError("Could not set the light bar: write failed") in drain(events)
    assert not session.closed


def test_only_latest_pending_color_is_written():
    session = FakeSession([])
    worker, events = make_worker([DS4], session)

    worker.step()
    for rgb in [(1, 1, 1), (2, 2, 2), (3, 3, 3)]:
        worker.request_color(rgb)
    worker.step()

    assert session.written == [(3, 3, 3)]
