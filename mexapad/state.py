from dataclasses import dataclass
from enum import Enum, auto


class Button(Enum):
    SQUARE = auto()
    CROSS = auto()
    CIRCLE = auto()
    TRIANGLE = auto()
    DPAD_UP = auto()
    DPAD_RIGHT = auto()
    DPAD_DOWN = auto()
    DPAD_LEFT = auto()
    L1 = auto()
    R1 = auto()
    L2 = auto()
    R2 = auto()
    L3 = auto()
    R3 = auto()
    SHARE = auto()
    OPTIONS = auto()
    PS = auto()
    TOUCHPAD = auto()


FULL_LEVEL = 10
STICK_CENTER = (128, 128)


class ChargeStatus(Enum):
    ON_BATTERY = auto()
    CHARGING = auto()
    CHARGED = auto()


@dataclass(frozen=True)
class ControllerState:
    battery_level: int
    is_charging: bool
    pressed: frozenset[Button]
    l2_analog: int = 0
    r2_analog: int = 0
    left_stick: tuple[int, int] = STICK_CENTER
    right_stick: tuple[int, int] = STICK_CENTER

    @property
    def battery_percent(self) -> int:
        """Approximate charge, following the Linux hid-sony driver mapping.

        On battery the level goes 0-9 and means (level + 1) * 10 percent.
        On cable it goes 0-10 while charging, and 11 once full.
        """
        level = self.battery_level if self.is_charging else self.battery_level + 1
        return min(level, FULL_LEVEL) * 10

    @property
    def charge_status(self) -> ChargeStatus:
        if not self.is_charging:
            return ChargeStatus.ON_BATTERY
        if self.battery_level > FULL_LEVEL:
            return ChargeStatus.CHARGED
        return ChargeStatus.CHARGING

    @property
    def charging_below_full(self) -> bool:
        """On cable and under 100%: the charging glow applies.

        Level 10 on cable already reads 100% but stays "charging" until the
        controller reports 11, which can take a long time or not come at all.
        """
        return self.charge_status is ChargeStatus.CHARGING and self.battery_percent < 100
