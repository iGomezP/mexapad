from mexapad.state import Button, ControllerState

BUTTON_SYMBOLS = {
    Button.SQUARE: "▢",
    Button.CROSS: "✕",
    Button.CIRCLE: "○",
    Button.TRIANGLE: "△",
}


def render(state: ControllerState) -> str:
    charging = "yes" if state.is_charging else "no"
    symbols = [
        BUTTON_SYMBOLS[button] for button in BUTTON_SYMBOLS if button in state.pressed
    ]
    pressed = " ".join(symbols) or "-"
    return f"Battery: {state.battery_level} | Charging: {charging} | Pressed: {pressed}"
