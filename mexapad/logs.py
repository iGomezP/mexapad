"""Always-on log file, so a problem can be traced after it happened.

Every start writes to mexapad.log next to settings.json: connections, losses,
light bar colors, setting changes and every error with its traceback. --debug
adds the fine detail (each light bar write). Each line carries the session id
of its run and the controller it is about, so one run and one controller can
be followed from start to end. Files rotate at 1 MB, three at most.
"""

import logging
import platform
import sys
import threading
import uuid
from logging.handlers import RotatingFileHandler
from pathlib import Path

from mexapad import __version__

LOG_NAME = "mexapad.log"
MAX_BYTES = 1_000_000
BACKUPS = 2  # mexapad.log, .1 and .2: three files at most
FORMAT = "%(asctime)s %(levelname)s [%(session)s] %(threadName)s %(name)s: %(message)s"

log = logging.getLogger("mexapad")


class _SessionFilter(logging.Filter):
    def __init__(self, session: str) -> None:
        super().__init__()
        self.session = session

    def filter(self, record: logging.LogRecord) -> bool:
        record.session = self.session
        return True


class _MexaPadHandler(RotatingFileHandler):
    """Marks the handler this module owns, so setting up twice replaces it."""


def setup_logging(directory: Path, debug: bool = False, session: str | None = None) -> Path:
    """Start the log file and catch crashes that would otherwise vanish."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / LOG_NAME
    root = logging.getLogger()
    for old in [h for h in root.handlers if isinstance(h, _MexaPadHandler)]:
        root.removeHandler(old)
        old.close()
    handler = _MexaPadHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
    handler.setFormatter(logging.Formatter(FORMAT))
    handler.addFilter(_SessionFilter(session or uuid.uuid4().hex[:8]))
    root.addHandler(handler)
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    _catch_crashes()
    log.info(
        "MexaPad %s started (Python %s, %s, %s%s)",
        __version__, platform.python_version(), platform.platform(),
        "installed" if getattr(sys, "frozen", False) else "from source",
        ", debug" if debug else "",
    )
    return path


def _catch_crashes() -> None:
    """Log uncaught errors in the main thread and in the controller threads."""
    previous_main = sys.excepthook

    def main_hook(kind, value, traceback):  # type: ignore[no-untyped-def]
        log.critical("unhandled error", exc_info=(kind, value, traceback))
        previous_main(kind, value, traceback)

    def thread_hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread else "unknown"
        log.error(
            "unhandled error in thread %s", name,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),  # type: ignore[arg-type]
        )

    if not getattr(sys.excepthook, "_mexapad", False):
        main_hook._mexapad = True  # type: ignore[attr-defined]
        sys.excepthook = main_hook
    threading.excepthook = thread_hook
