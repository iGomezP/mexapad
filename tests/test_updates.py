import json
import tomllib
from pathlib import Path

import pytest

import mexapad
from mexapad.updates import Release, newer_release, parse_version, release_api_url

REPO = "someone/mexapad"


def payload(tag, url=None):
    return {"tag_name": tag, "html_url": url or f"https://github.com/{REPO}/releases/tag/{tag}"}


def fetch_returning(data):
    calls = []

    def fetch(url):
        calls.append(url)
        return data

    fetch.calls = calls
    return fetch


def test_newer_release_is_returned_with_its_page():
    fetch = fetch_returning(payload("v0.2.0"))

    release = newer_release("0.1.0", fetch, REPO)

    assert release == Release("0.2.0", f"https://github.com/{REPO}/releases/tag/v0.2.0")
    assert fetch.calls == [release_api_url(REPO)]


@pytest.mark.parametrize("tag", ["v0.1.0", "0.1.0", "v0.0.9"])
def test_same_or_older_release_is_ignored(tag):
    assert newer_release("0.1.0", fetch_returning(payload(tag)), REPO) is None


def test_versions_compare_as_numbers_not_text():
    assert parse_version("v0.10.0") > parse_version("0.9.0")
    assert newer_release("0.9.0", fetch_returning(payload("v0.10.0")), REPO) is not None


def test_no_repo_means_no_request():
    fetch = fetch_returning(payload("v9.0.0"))

    assert newer_release("0.1.0", fetch, "") is None
    assert fetch.calls == []


@pytest.mark.parametrize("error", [OSError("offline"), ValueError("not json")])
def test_network_or_json_errors_are_silent(error):
    def fetch(url):
        raise error

    assert newer_release("0.1.0", fetch, REPO) is None


@pytest.mark.parametrize(
    "data",
    [
        payload("latest"),
        payload("v1.0.0-beta"),
        {"tag_name": "v1.0.0"},
        {"html_url": f"https://github.com/{REPO}/releases/tag/v1.0.0"},
        [],
        payload("v1.0.0", "https://evil.example/releases/tag/v1.0.0"),
        payload("v1.0.0", "https://github.com/other/repo/releases/tag/v1.0.0"),
    ],
)
def test_malformed_or_foreign_releases_are_ignored(data):
    assert newer_release("0.1.0", fetch_returning(data), REPO) is None


def test_package_version_is_the_project_version():
    pyproject = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))

    assert pyproject["tool"]["setuptools"]["dynamic"]["version"] == {"attr": "mexapad.__version__"}
    assert "version" in pyproject["project"]["dynamic"]
    assert parse_version(mexapad.__version__) >= (0, 1, 0)


def test_settings_remember_the_update_check_choice(tmp_path):
    from mexapad.settings import Settings, load_settings, save_settings

    path = tmp_path / "settings.json"
    assert Settings().check_updates is True
    save_settings(path, Settings(check_updates=False))

    assert json.loads(path.read_text(encoding="utf-8"))["check_updates"] is False
    assert load_settings(path).check_updates is False


def test_background_check_posts_only_a_newer_release():
    from mexapad.updates import UpdateFound, start_update_check

    found = []
    start_update_check(found.append, "0.1.0", fetch_returning(payload("v0.2.0")), REPO).join(2)
    start_update_check(found.append, "0.2.0", fetch_returning(payload("v0.2.0")), REPO).join(2)

    assert found == [UpdateFound(Release("0.2.0", f"https://github.com/{REPO}/releases/tag/v0.2.0"))]


@pytest.mark.parametrize(
    "error",
    [
        __import__("http.client").client.BadStatusLine("x"),
        __import__("http.client").client.IncompleteRead(b""),
        __import__("http.client").client.RemoteDisconnected(),
    ],
)
def test_broken_http_responses_are_silent(error):
    def fetch(url):
        raise error

    assert newer_release("0.1.0", fetch, REPO) is None


def test_background_check_never_leaks_an_exception(monkeypatch):
    import threading

    from mexapad import updates

    leaked = []
    monkeypatch.setattr(threading, "excepthook", leaked.append)
    monkeypatch.setattr(updates, "newer_release", lambda *args: 1 / 0)
    found = []

    updates.start_update_check(found.append, "0.1.0", fetch_returning(payload("v0.2.0")), REPO).join(2)

    assert found == [] and leaked == []


def test_release_workflow_calls_inno_setup_by_its_full_path():
    workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

    assert r"Inno Setup 6\ISCC.exe" in workflow
    assert "\n          iscc " not in workflow


def test_the_check_points_at_the_public_github_mirror():
    from mexapad.updates import RELEASES_REPO

    assert RELEASES_REPO == "iGomezP/mexapad"
    assert release_api_url(RELEASES_REPO) == "https://api.github.com/repos/iGomezP/mexapad/releases/latest"
