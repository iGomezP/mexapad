from pad_monitor.state import ControllerState

BT_STATUS_INDEX = 32
BATTERY_LEVEL_MASK = 0x0F
CABLE_CONNECTED_FLAG = 0x10


def parse_report(report: list[int]) -> ControllerState:
    status = report[BT_STATUS_INDEX]
    return ControllerState(
        battery_level=status & BATTERY_LEVEL_MASK,
        is_charging=(status & CABLE_CONNECTED_FLAG) != 0,
        pressed=frozenset(),
    )
