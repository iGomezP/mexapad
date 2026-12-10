import pytest

from mexapad.state import Button, ControllerState
from mexapad.view_model import (
    battery_headline,
    charge_badge,
    charge_label,
    color_hex,
    hex_byte,
    level_caption,
    pressed_summary,
)


def make_state(level=8, cable=False, pressed=()):
    return ControllerState(battery_level=level, is_charging=cable, pressed=frozenset(pressed))


def test_battery_headline_shows_percent():
    assert battery_headline(make_state(level=8)) == "90%"


@pytest.mark.parametrize(
    ("level", "cable", "caption"),
    [(8, False, "Level 8 of 9"), (5, True, "Level 5 of 11"), (11, True, "Level 11 of 11")],
)
def test_level_caption_uses_scale_of_current_power_source(level, cable, caption):
    assert level_caption(make_state(level=level, cable=cable)) == caption


@pytest.mark.parametrize(
    ("level", "cable", "label"),
    [(8, False, "On battery"), (5, True, "⚡ Charging"), (11, True, "⚡ Charged")],
)
def test_charge_label(level, cable, label):
    assert charge_label(make_state(level=level, cable=cable)) == label


def test_pressed_summary_lists_all_buttons_in_fixed_order():
    state = make_state(pressed=[Button.R1, Button.DPAD_UP, Button.CROSS])

    assert pressed_summary(state) == "✕ ↑ R1"


def test_pressed_summary_when_nothing_pressed():
    assert pressed_summary(make_state()) == "-"


def test_hex_byte_and_color_formatting():
    assert hex_byte(0x08) == "0x08"
    assert color_hex((0x7C, 0x5C, 0xFF)) == "#7C5CFF"


@pytest.mark.parametrize(
    ("level", "cable", "word", "bolt"),
    [(8, False, "On battery", False), (5, True, "Charging", True), (11, True, "Charged", True)],
)
def test_charge_badge_splits_the_bolt_from_the_word(level, cable, word, bolt):
    assert charge_badge(make_state(level=level, cable=cable)) == (word, bolt)
