import pytest

from mexapad.colors import (
    DEFAULT_BRIGHTNESS,
    PLAYER_COLORS,
    ColorConflictError,
    ColorRegistry,
    color_distance,
)

RED = (0xFF, 0x3B, 0x3B)
NEAR_RED = (0xFF, 0x3C, 0x32)
ORANGE = (0xFF, 0x9F, 0x1C)
PURPLE = (0x7C, 0x5C, 0xFF)
BLUE = (0x2F, 0x6B, 0xFF)
BLACK = (0, 0, 0)


def test_distance_is_zero_for_same_color_and_symmetric():
    assert color_distance(RED, RED) == 0
    assert color_distance(RED, ORANGE) == color_distance(ORANGE, RED)


@pytest.mark.parametrize(("a", "b"), [(RED, ORANGE), (PURPLE, BLUE)])
def test_distinguishable_palette_colors_are_far_apart(a, b):
    assert color_distance(a, b) >= 100


def test_player_colors_are_all_distinguishable():
    for index, a in enumerate(PLAYER_COLORS):
        for b in PLAYER_COLORS[index + 1 :]:
            assert color_distance(a, b) >= 100


def test_new_controllers_get_distinct_default_colors():
    registry = ColorRegistry()

    first = registry.assign_default("a")
    second = registry.assign_default("b")

    assert first == PLAYER_COLORS[0]
    assert second == PLAYER_COLORS[1]


def test_released_color_is_reused():
    registry = ColorRegistry()
    registry.assign_default("a")
    registry.assign_default("b")

    registry.release("a")

    assert registry.assign_default("c") == PLAYER_COLORS[0]


def test_assign_default_is_stable_for_known_controller():
    registry = ColorRegistry()
    first = registry.assign_default("a")

    assert registry.assign_default("a") == first


def test_setting_a_color_too_close_to_another_controller_is_refused():
    registry = ColorRegistry()
    registry.set("a", PURPLE, 100)
    registry.set("b", RED, 100)

    with pytest.raises(ColorConflictError) as error:
        registry.set("a", NEAR_RED, 100)

    assert error.value.other_key == "b"
    assert error.value.other_rgb == RED
    assert registry.color_of("a") == (PURPLE, 100)


def test_conflict_ignores_brightness_of_the_same_hue():
    registry = ColorRegistry()
    registry.set("b", RED, 100)

    with pytest.raises(ColorConflictError):
        registry.set("a", RED, 30)


@pytest.mark.parametrize(("rgb", "brightness"), [(BLACK, 100), (RED, 0)])
def test_lights_off_never_conflict(rgb, brightness):
    registry = ColorRegistry()
    registry.set("b", RED, 100)
    registry.set("c", BLACK, 100)

    registry.set("a", rgb, brightness)

    assert registry.color_of("a") == (rgb, brightness)


def test_a_controller_never_conflicts_with_itself():
    registry = ColorRegistry()
    registry.set("a", RED, 100)

    registry.set("a", NEAR_RED, 100)

    assert registry.color_of("a") == (NEAR_RED, 100)


def test_used_by_others_lists_owners_of_near_colors():
    registry = ColorRegistry()
    registry.set("a", PURPLE, 100)
    registry.set("b", RED, 100)

    assert registry.used_by_others("a", NEAR_RED) == "b"
    assert registry.used_by_others("a", ORANGE) is None
    assert registry.used_by_others("b", NEAR_RED) is None


def test_assign_default_prefers_a_free_remembered_color():
    registry = ColorRegistry()

    assert registry.assign_default("a", preferred=((0, 0, 255), 40)) == (0, 0, 255)
    assert registry.color_of("a") == ((0, 0, 255), 40)


def test_assign_default_ignores_a_remembered_color_already_taken():
    registry = ColorRegistry()
    registry.set("a", (0, 0, 255), 100)

    assert registry.assign_default("b", preferred=((0, 0, 250), 100)) != (0, 0, 250)


def test_default_colors_start_dim_to_save_battery():
    registry = ColorRegistry()

    registry.assign_default("a")

    assert registry.color_of("a") == (PLAYER_COLORS[0], DEFAULT_BRIGHTNESS) == (PLAYER_COLORS[0], 20)
