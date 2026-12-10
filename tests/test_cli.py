import pytest

from mexapad.__main__ import parse_args


def test_default_mode_is_desktop_window():
    args = parse_args([])

    assert (args.terminal, args.color) == (False, None)


def test_terminal_flag():
    assert parse_args(["--terminal"]).terminal


def test_color_option_is_validated_and_parsed():
    assert parse_args(["--color", "#7C5CFF"]).color == (0x7C, 0x5C, 0xFF)


def test_invalid_color_exits_with_usage_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        parse_args(["--color", "purple"])

    assert exit_info.value.code == 2
    assert "expected RRGGBB" in capsys.readouterr().err


def test_debug_flag_defaults_off():
    assert parse_args([]).debug is False
    assert parse_args(["--debug"]).debug is True
