<img src="mexapad/assets/mexapad.png" alt="" width="64" align="right">

# MexaPad

See your DualShock 4 battery, watch every button live, and change the light bar color from a small desktop app. Several controllers at once, each in its own tab.

![MexaPad main window](docs/screenshot.png)

## What it does

| Feature | Details |
|---|---|
| Battery | Percent, raw level and charge status: on battery, charging or charged |
| Live buttons | Face buttons, D-pad (with diagonals), L1/R1/L2/R2, L3/R3, Share, Options, PS, touchpad click, analog L2/R2 |
| Sticks | Live position of both sticks, highlighted when pressed (L3/R3) |
| Light bar | Presets or any RGB color, plus brightness, over USB or Bluetooth |
| Several controllers | One tab per controller, grouped by generation (PS4 / PS5). A controller on cable and Bluetooth at the same time shows as one tab |
| Distinct colors | Each controller gets its own light bar color, starting at 10% brightness to save battery; colors in use by another controller are locked |
| Blink to find | Blinks the light bar of the selected controller for two seconds, so you know which one it is |
| Power off | Turns a Bluetooth controller off from the app, or automatically after 5–60 idle minutes (stick drift and trigger noise are ignored) |
| Low battery | A Windows notification, and optionally a light bar blink, when a controller on battery drops to 30%, 20% or 10% (your choice) |
| Remembers | Each controller's color and brightness (by its MAC) and your preferences, in `%APPDATA%\MexaPad\settings.json` |
| Connection | Finds controllers automatically and picks them up again after they drop |

Works with the DualShock 4 v1 (`0x05C4`), v2 (`0x09CC`) and the USB wireless adapter (`0x0BA0`). A DualSense is listed in its own PS5 group but not read yet. The code keeps the HID protocol behind a small parser, so it can be added as a new protocol module.

## Quick start (Windows)

Requires Python 3.12+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m mexapad
```

Pair the controller over Bluetooth (hold **Share + PS** until the light bar flashes) or plug it in with a USB cable.

### Other modes

```powershell
python -m mexapad --terminal        # live state in the terminal
python -m mexapad --color 7C5CFF    # set the light bar of the first controller and exit
python -m mexapad --debug           # log connections and light bar writes to debug.log
```

## Known limitations

- **Steam Input** takes over the controller: it can reset the light bar and opens Big Picture on the PS button. Close Steam, or turn off *PlayStation Controller Support* in Steam → Settings → Controller.
- **Battery percent is approximate.** The controller reports a level, not a percent. MexaPad follows the mapping used by the Linux `hid-sony` driver: on battery the level goes 0–9, on cable 0–10 while charging and 11 when full.
- Brightness has no setting of its own on the DS4: MexaPad dims the RGB values, so very low brightness also shifts the color slightly.
- The light bar color is not saved on the controller: it resets when the controller turns off.
- Power off only works over Bluetooth: on a cable the controller is powered by USB and stays on. MexaPad drops the Bluetooth link (`IOCTL_BTH_DISCONNECT_DEVICE`) and the controller shuts itself down, like a PS4 does.
- Auto power off needs the window open: the terminal mode does not power controllers off.
- Distinct colors only cover colors MexaPad applied: the controller cannot report the color another app set.
- Telling USB and Bluetooth apart as one controller relies on the MAC. Over USB MexaPad reads it from feature report `0x81`; if that fails, the cable connection shows as its own tab.

## How it works

```
discovery → manager → worker (one per controller) → ds4.parse_report → ControllerState → gui / terminal_view
 (group by MAC)  (tabs, colors)   (HID thread)            (bytes)          (neutral model)   (presentation)
```

- `ds4.py` turns input reports into a `ControllerState`. USB sends report `0x01`; Bluetooth sends `0x11` with the same layout shifted by two bytes.
- `lightbar.py` builds output reports: `0x05` over USB, `0x11` over Bluetooth with a CRC-32 at the end.
- `discovery.py` groups HID interfaces into physical controllers by MAC (Bluetooth serial number, or a feature report over USB).
- `manager.py` keeps one worker, one name and one color per controller; `colors.py` decides when two colors are too close.
- `worker.py` owns one HID session on a background thread and publishes events to the UI; `idle.py` decides when a controller sat untouched.
- `bluetooth.py` powers a controller off; `battery_alerts.py` sends the low battery notification; `settings.py` keeps colors and preferences.
- `tools/peek.py` prints raw reports, useful when exploring a new controller.

## Development

```powershell
pip install -r requirements-dev.txt
python -m pytest
python -m mypy
```

`typings/hid.pyi` is a hand-maintained stub: `hidapi` is a compiled module without type information.

The app icon is drawn in code: `python tools/make_icon.py` (needs Pillow from `requirements-dev.txt`) rewrites `mexapad/assets/`.

## License

MIT © 2026 [Zevaken](https://zevaken.com/en/)

MexaPad is an independent project and is not affiliated with or endorsed by Sony Interactive Entertainment.
