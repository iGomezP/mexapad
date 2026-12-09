from mexapad.state import Button, ControllerState
from mexapad.terminal_view import render


def make_state(battery_level=8, is_charging=False, pressed=()):
    return ControllerState(
        battery_level=battery_level,
        is_charging=is_charging,
        pressed=frozenset(pressed),
    )


def test_idle_state_renders_battery_and_no_buttons():
    assert render(make_state()) == "Battery: 8 | Charging: no | Pressed: -"


def test_charging_state_renders_yes():
    assert "Charging: yes" in render(make_state(battery_level=11, is_charging=True))


def test_pressed_buttons_render_in_fixed_order():
    state = make_state(pressed=[Button.TRIANGLE, Button.SQUARE])

    assert render(state).endswith("Pressed: ▢ △")
