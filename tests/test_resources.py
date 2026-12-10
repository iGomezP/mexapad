from mexapad.resources import ICON_ICO, ICON_PNG


def test_icon_files_ship_with_the_package():
    assert ICON_ICO.is_file() and ICON_ICO.suffix == ".ico"
    assert ICON_PNG.is_file() and ICON_PNG.suffix == ".png"
