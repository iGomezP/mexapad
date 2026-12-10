from mexapad.battery_alerts import LowBatteryWatch, toast_script
from mexapad.state import ControllerState


def on_battery(level):
    return ControllerState(level, False, frozenset())


def on_cable(level):
    return ControllerState(level, True, frozenset())


def test_warns_once_when_battery_drops_to_threshold():
    watch = LowBatteryWatch(threshold=20)

    results = [watch.check("k", on_battery(level)) for level in (3, 2, 1, 1, 0)]

    assert results == [False, False, True, False, False]


def test_charging_rearms_the_warning():
    watch = LowBatteryWatch(threshold=20)
    assert watch.check("k", on_battery(1))
    watch.check("k", on_cable(5))

    assert watch.check("k", on_battery(1)) is True


def test_never_warns_while_on_cable():
    watch = LowBatteryWatch(threshold=20)

    assert watch.check("k", on_cable(0)) is False


def test_each_controller_is_tracked_apart():
    watch = LowBatteryWatch(threshold=20)
    assert watch.check("a", on_battery(1))

    assert watch.check("b", on_battery(1)) is True


def test_forgotten_controller_warns_again():
    watch = LowBatteryWatch(threshold=20)
    watch.check("k", on_battery(1))
    watch.forget("k")

    assert watch.check("k", on_battery(1)) is True


def test_toast_script_escapes_text_for_xml_and_powershell():
    script = toast_script("Controller <1> & 'you'", "10% left")

    assert "Controller &lt;1&gt; &amp; ''you''" in script
    assert "10% left" in script


def test_zero_threshold_never_warns():
    watch = LowBatteryWatch(threshold=0)

    assert watch.check("k", on_battery(0)) is False


def test_threshold_can_change_while_running():
    watch = LowBatteryWatch(threshold=10)
    assert watch.check("k", on_battery(2)) is False

    watch.threshold = 30

    assert watch.check("k", on_battery(2)) is True


def test_toast_script_shows_the_app_icon(tmp_path):
    icon = tmp_path / "my icon.png"

    script = toast_script("Low", "10% left", icon=icon)

    assert 'placement="appLogoOverride"' in script
    assert icon.as_uri() in script
