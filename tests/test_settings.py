import json

from mexapad.settings import Settings, load_settings, save_settings


def test_missing_file_gives_defaults(tmp_path):
    assert load_settings(tmp_path / "nope.json") == Settings()


def test_round_trip(tmp_path):
    path = tmp_path / "dir" / "settings.json"
    settings = Settings(colors={"1c:66:6d:cb:bb:c9": ((255, 0, 0), 40)}, idle_minutes=30, low_battery_blink=False)

    save_settings(path, settings)

    assert load_settings(path) == settings


def test_corrupt_file_gives_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")

    assert load_settings(path) == Settings()


def test_bad_entries_are_skipped(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({
        "colors": {
            "aa:bb:cc:dd:ee:ff": {"rgb": "00FF00", "brightness": 50},
            "bad-color": {"rgb": "zz", "brightness": 50},
            "bad-brightness": {"rgb": "00FF00", "brightness": 500},
        },
        "idle_minutes": "soon",
    }), encoding="utf-8")

    settings = load_settings(path)

    assert settings.colors == {"aa:bb:cc:dd:ee:ff": ((0, 255, 0), 50)}
    assert settings.idle_minutes == Settings().idle_minutes


def test_low_battery_percent_defaults_to_20_and_round_trips(tmp_path):
    path = tmp_path / "settings.json"
    assert Settings().low_battery_percent == 20

    save_settings(path, Settings(low_battery_percent=30))

    assert load_settings(path).low_battery_percent == 30


def test_low_battery_percent_outside_the_choices_falls_back(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"low_battery_percent": 5}), encoding="utf-8")

    assert load_settings(path).low_battery_percent == 20


def test_charging_preferences_default_on_and_round_trip(tmp_path):
    path = tmp_path / "settings.json"
    assert (Settings().charging_glow, Settings().notify_full) == (True, True)

    save_settings(path, Settings(charging_glow=False, notify_full=False))

    loaded = load_settings(path)
    assert (loaded.charging_glow, loaded.notify_full) == (False, False)
