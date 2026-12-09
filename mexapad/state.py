from dataclasses import dataclass
from enum import Enum, auto


class Button(Enum):
    SQUARE = auto()
    CROSS = auto()
    CIRCLE = auto()
    TRIANGLE = auto()


@dataclass(frozen=True)
class ControllerState:
    battery_level: int
    is_charging: bool
    pressed: frozenset[Button]
