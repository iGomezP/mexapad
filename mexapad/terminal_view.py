from mexapad.state import ControllerState
from mexapad.view_model import pressed_summary


def render(state: ControllerState) -> str:
    charging = "yes" if state.is_charging else "no"
    return (
        f"Battery: {state.battery_level} | Charging: {charging} | "
        f"Pressed: {pressed_summary(state)}"
    )
