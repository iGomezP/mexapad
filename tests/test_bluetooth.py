from mexapad.bluetooth import bth_addr


def test_bth_addr_is_the_mac_as_a_number():
    assert bth_addr("1c:66:6d:cb:bb:c9") == 0x1C666DCBBBC9


def test_bth_addr_little_endian_bytes_are_the_reversed_mac():
    assert bth_addr("1c:66:6d:cb:bb:c9").to_bytes(8, "little") == bytes(
        [0xC9, 0xBB, 0xCB, 0x6D, 0x66, 0x1C, 0, 0]
    )
