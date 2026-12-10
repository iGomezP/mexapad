"""Tell the user when a newer MexaPad is published. Never downloads anything.

MexaPad asks the GitHub Releases API for the latest published release and,
if it is newer, offers its page. Drafts and pre-releases are not "latest".
"""

import http.client
import json
import logging
import re
import threading
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from mexapad import __version__

log = logging.getLogger(__name__)

# "owner/name" of the public GitHub mirror, cased as GitHub returns it. Empty: the check is off.
RELEASES_REPO = "iGomezP/mexapad"
TIMEOUT_S = 5
VERSION_PATTERN = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")

Fetch = Callable[[str], object]


@dataclass(frozen=True)
class Release:
    version: str
    url: str


def parse_version(text: str) -> tuple[int, int, int]:
    match = VERSION_PATTERN.match(text.strip())
    if match is None:
        raise ValueError(f"Not a release version: {text!r}")
    major, minor, patch = (int(part) for part in match.groups())
    return major, minor, patch


def release_api_url(repo: str) -> str:
    return f"https://api.github.com/repos/{repo}/releases/latest"


def fetch_json(url: str) -> object:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": f"MexaPad/{__version__}"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        return json.load(response)


def newer_release(current: str, fetch: Fetch = fetch_json, repo: str = RELEASES_REPO) -> Release | None:
    """The latest release if it is newer than `current`; None on any doubt."""
    if not repo:
        return None
    try:
        data = fetch(release_api_url(repo))
    except (OSError, ValueError, http.client.HTTPException) as error:
        log.info("update check skipped: %s", error)  # offline, rate limited or bad JSON
        return None
    if not isinstance(data, dict):
        return None
    tag, url = data.get("tag_name"), data.get("html_url")
    if not isinstance(tag, str) or not isinstance(url, str):
        return None
    # Only ever open this repo's own release pages.
    if not url.startswith(f"https://github.com/{repo}/releases/"):
        return None
    try:
        latest = parse_version(tag)
        if latest <= parse_version(current):
            return None
    except ValueError:
        return None
    return Release(".".join(map(str, latest)), url)


@dataclass(frozen=True)
class UpdateFound:
    """Event for the window: a newer release is out."""

    release: Release


def start_update_check(
    post: Callable[[UpdateFound], None],
    current: str = __version__,
    fetch: Fetch = fetch_json,
    repo: str = RELEASES_REPO,
) -> threading.Thread:
    """Check in the background so a slow network never blocks the window."""

    def run() -> None:
        try:
            release = newer_release(current, fetch, repo)
        except Exception:  # a failed check must stay silent: it is only a hint
            log.warning("update check failed", exc_info=True)
            return
        log.info("update check: %s", f"{release.version} is out" if release else "no newer release")
        if release is not None:
            post(UpdateFound(release))

    thread = threading.Thread(target=run, name="update-check", daemon=True)
    thread.start()
    return thread
