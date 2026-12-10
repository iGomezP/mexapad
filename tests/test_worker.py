import queue

from mexapad.worker import (
    IDENTIFY_FLASH,
    IDENTIFY_SECONDS,
    ColorApplied,
    IdleExpired,
    ControllerWorker,
    StateUpdated,
    WorkerError,
)

BT_INFO = {"path": b"p", "bus_type": 2}


def bt_report(buttons=0x08, status=0x08):
    report = [0] * 78
    report[0] = 0x11
    report[3:7] = [0x80] * 4
    report[7] = buttons
    report[32] = status
    return report


class FakeSession:
    def __init__(self, reports=(), fail_write=False):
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

    def set_lightbar(self, rgb, flash=(0, 0)):
        if self.fail_write:
            raise OSError("write failed")
        self.written.append((rgb, flash))

    def close(self):
        self.closed = True


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make_worker(session, clock=None):
    events = queue.Queue()
    worker = ControllerWorker(
        "k", BT_INFO, events, open_session=lambda info: session, clock=clock or Clock()
    )
    return worker, events


def drain(events):
    items = []
    while not events.empty():
        items.append(events.get_nowait())
    return items


def test_publishes_parsed_state_with_its_key():
    worker, events = make_worker(FakeSession([bt_report(buttons=0x28)]))

    worker.step()
    worker.step()

    [update] = drain(events)
    assert isinstance(update, StateUpdated)
    assert (update.key, update.raw_buttons, update.raw_status) == ("k", 0x28, 0x08)


def test_unsupported_reports_are_skipped():
    worker, events = make_worker(FakeSession([[0x01, 0, 0, 0, 0, 0x08], bt_report()]))

    for _ in range(3):
        worker.step()

    assert [type(event) for event in drain(events)] == [StateUpdated]


def test_read_error_closes_session_and_finishes():
    session = FakeSession([OSError("device gone")])
    worker, _events = make_worker(session)

    worker.step()
    worker.step()

    assert session.closed and worker.finished


def test_open_error_is_reported_and_finishes():
    events = queue.Queue()

    def refuse(info):
        raise OSError("access denied")

    worker = ControllerWorker("k", BT_INFO, events, open_session=refuse)
    worker.step()

    assert worker.finished
    assert drain(events) == [WorkerError("k", "Could not open the controller: access denied")]


def test_color_command_is_written_and_confirmed():
    session = FakeSession()
    worker, events = make_worker(session)

    worker.step()
    worker.request_color((1, 2, 3))
    worker.step()

    assert session.written == [((1, 2, 3), (0, 0))]
    assert ColorApplied("k", (1, 2, 3)) in drain(events)


def test_only_latest_pending_color_is_written():
    session = FakeSession()
    worker, _events = make_worker(session)

    worker.step()
    for rgb in [(1, 1, 1), (2, 2, 2), (3, 3, 3)]:
        worker.request_color(rgb)
    worker.step()

    assert session.written == [((3, 3, 3), (0, 0))]


def test_color_write_failure_is_reported_without_finishing():
    session = FakeSession(fail_write=True)
    worker, events = make_worker(session)

    worker.step()
    worker.request_color((1, 2, 3))
    worker.step()

    assert WorkerError("k", "Could not set the light bar: write failed") in drain(events)
    assert not worker.finished


def test_identify_flashes_then_restores_solid_color():
    session = FakeSession()
    clock = Clock()
    worker, _events = make_worker(session, clock)

    worker.step()
    worker.request_identify((9, 9, 9))
    worker.step()
    clock.now = IDENTIFY_SECONDS - 0.1
    worker.step()
    clock.now = IDENTIFY_SECONDS + 0.1
    worker.step()

    assert session.written == [((9, 9, 9), IDENTIFY_FLASH), ((9, 9, 9), (0, 0))]


def test_idle_controller_publishes_idle_expired_once():
    clock = Clock()
    session = FakeSession([bt_report(), bt_report(), bt_report()])
    worker, events = make_worker(session, clock)
    worker.set_idle_timeout(60)

    worker.step()
    for now in (0, 61, 62):
        clock.now = now
        worker.step()

    assert [e for e in drain(events) if isinstance(e, IdleExpired)] == [IdleExpired("k")]


def test_light_bar_writes_are_logged(caplog):
    caplog.set_level("DEBUG", logger="mexapad")
    worker, _events = make_worker(FakeSession())

    worker.step()
    worker.request_color((1, 2, 3))
    worker.step()

    assert "k light bar #010203 flash (0, 0)" in caplog.text


CHARGING = 0x17  # cable + level 7
CHARGED = 0x1B  # cable + level 11


def run_reports(worker, clock, statuses, color=(1, 2, 3), step_s=0.5):
    worker.step()  # connect
    worker.request_color(color)
    for i, _status in enumerate(statuses):
        clock.now = i * step_s
        worker.step()


def test_color_is_written_again_when_charging_completes():
    # The DS4 turns its own light bar off when the battery is full.
    clock = Clock()
    session = FakeSession([bt_report(status=CHARGING), bt_report(status=CHARGED)])
    worker, _events = make_worker(session, clock)

    run_reports(worker, clock, [CHARGING, CHARGED])

    assert session.written == [((1, 2, 3), (0, 0)), ((1, 2, 3), (0, 0))]


def test_charging_glow_pulses_orange_then_restores_the_color():
    clock = Clock()
    session = FakeSession([bt_report(status=CHARGING)] * 3 + [bt_report(status=CHARGED)])
    worker, _events = make_worker(session, clock)
    worker.set_charging_glow(True)

    run_reports(worker, clock, [CHARGING] * 3 + [CHARGED])

    glow = [rgb for rgb, _flash in session.written[1:-1]]
    assert glow and all(r > g and b == 0 for r, g, b in glow)
    assert len(set(glow)) > 1  # it pulses, not a fixed orange
    assert session.written[-1] == ((1, 2, 3), (0, 0))


def test_no_glow_while_on_battery():
    clock = Clock()
    session = FakeSession([bt_report()] * 3)
    worker, _events = make_worker(session, clock)
    worker.set_charging_glow(True)

    run_reports(worker, clock, [0x08] * 3)

    assert session.written == [((1, 2, 3), (0, 0))]


def test_turning_the_glow_off_while_charging_restores_the_color():
    clock = Clock()
    session = FakeSession([bt_report(status=CHARGING)] * 3)
    worker, _events = make_worker(session, clock)
    worker.set_charging_glow(True)

    run_reports(worker, clock, [CHARGING] * 2)
    worker.set_charging_glow(False)
    clock.now = 5
    worker.step()

    assert session.written[-1] == ((1, 2, 3), (0, 0))


def test_glow_stops_at_100_percent_while_still_on_cable():
    # Level 10 on cable shows 100% but is not "charged" (level 11) yet.
    at_100 = 0x1A
    clock = Clock()
    session = FakeSession([bt_report(status=CHARGING)] * 2 + [bt_report(status=at_100)] * 2)
    worker, _events = make_worker(session, clock)
    worker.set_charging_glow(True)

    run_reports(worker, clock, [CHARGING] * 2 + [at_100] * 2)

    assert session.written[-1] == ((1, 2, 3), (0, 0))
    assert session.written[-2] != ((1, 2, 3), (0, 0))  # the color returns once, not every report


def test_read_failure_is_logged_as_a_warning_with_the_controller(caplog):
    caplog.set_level("INFO", logger="mexapad")
    worker, _events = make_worker(FakeSession([OSError("device gone")]))

    worker.step()
    worker.step()

    assert ("WARNING", "k read failed, closing: device gone") in [(r.levelname, r.getMessage()) for r in caplog.records]


def test_applied_color_is_logged_at_info(caplog):
    caplog.set_level("INFO", logger="mexapad")
    worker, _events = make_worker(FakeSession())

    worker.step()
    worker.request_color((1, 2, 3))
    worker.step()

    assert ("INFO", "k light bar set to #010203") in [(r.levelname, r.getMessage()) for r in caplog.records]
