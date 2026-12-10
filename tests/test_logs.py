import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

import pytest

import mexapad
from mexapad import logs


@pytest.fixture
def clean_logging(monkeypatch):
    """Give each test a bare root logger and put the hooks back afterwards."""
    root = logging.getLogger()
    saved = (root.handlers[:], root.level)
    root.handlers = []
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    yield
    for handler in root.handlers:
        handler.close()
    root.handlers, root.level = saved


def read(path):
    for handler in logging.getLogger().handlers:
        handler.flush()
    return path.read_text(encoding="utf-8")


def test_log_is_written_without_debug_at_info_level(tmp_path, clean_logging):
    path = logs.setup_logging(tmp_path, debug=False, session="s1")
    logging.getLogger("mexapad.manager").info("controller found")
    logging.getLogger("mexapad.worker").debug("light bar write")

    text = read(path)
    assert path == tmp_path / "mexapad.log"
    assert "controller found" in text
    assert "light bar write" not in text


def test_debug_adds_the_fine_detail(tmp_path, clean_logging):
    path = logs.setup_logging(tmp_path, debug=True, session="s1")
    logging.getLogger("mexapad.worker").debug("light bar write")

    assert "light bar write" in read(path)


def test_every_line_carries_the_session_and_the_start_line_names_the_version(tmp_path, clean_logging):
    path = logs.setup_logging(tmp_path, debug=False, session="abc123")
    logging.getLogger("mexapad.manager").warning("something odd")

    lines = read(path).splitlines()
    assert all("[abc123]" in line for line in lines)
    assert f"MexaPad {mexapad.__version__} started" in lines[0]
    assert "WARNING" in lines[-1]


def test_log_files_are_capped(tmp_path, clean_logging):
    logs.setup_logging(tmp_path, debug=False, session="s1")

    [handler] = [h for h in logging.getLogger().handlers if isinstance(h, RotatingFileHandler)]
    assert (handler.maxBytes, handler.backupCount) == (logs.MAX_BYTES, logs.BACKUPS)
    assert logs.MAX_BYTES == 1_000_000 and logs.BACKUPS == 2  # three files at most


def test_setting_up_twice_does_not_write_lines_twice(tmp_path, clean_logging):
    logs.setup_logging(tmp_path, debug=False, session="s1")
    path = logs.setup_logging(tmp_path, debug=False, session="s1")
    logging.getLogger("mexapad").info("once")

    assert read(path).count("once") == 1


def test_crash_in_a_controller_thread_is_logged_with_its_traceback(tmp_path, clean_logging):
    path = logs.setup_logging(tmp_path, debug=False, session="s1")

    def boom():
        raise RuntimeError("worker exploded")

    thread = threading.Thread(target=boom, name="worker-1")
    thread.start()
    thread.join()

    text = read(path)
    assert "ERROR" in text and "worker-1" in text
    assert "RuntimeError: worker exploded" in text and "Traceback" in text


def test_crash_in_the_main_thread_is_logged(tmp_path, clean_logging):
    path = logs.setup_logging(tmp_path, debug=False, session="s1")

    try:
        raise ValueError("main exploded")
    except ValueError:
        sys.excepthook(*sys.exc_info())

    assert "ValueError: main exploded" in read(path)


def test_log_directory_is_created(tmp_path, clean_logging):
    path = logs.setup_logging(tmp_path / "new" / "dir", debug=False, session="s1")

    assert path.parent.is_dir()
