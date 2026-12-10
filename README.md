<p align="center">
  <img src="docs/banner.png" alt="MexaPad: battery, buttons and light bar for your DualShock 4" width="100%">
</p>

<p align="center">
  <img alt="Windows" src="https://img.shields.io/badge/Windows-10%20%7C%2011-7C5CFF">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12%2B-7C5CFF">
  <img alt="No drivers" src="https://img.shields.io/badge/drivers-none-3DDC84">
  <img alt="License MIT" src="https://img.shields.io/badge/license-MIT-22D3EE">
</p>

# MexaPad

**Your controller has more to say than Windows lets it.** MexaPad shows every DualShock 4 you connect: how much battery is left, whether it is charging, every button and stick live, and a light bar you can recolor. When you stop playing, it can also turn the controller off for you.

It's a small desktop app. It doesn't install a driver and doesn't pretend to be an Xbox controller. Open it, look, close it. Your games keep seeing your controller exactly as before.

![MexaPad main window](docs/screenshot.png)

## Why MexaPad?

I play on PC with DualShock 4 controllers, and these little annoyances kept piling up:

- 🔋 **"How much battery is left?"** Windows shows a battery icon for some controllers, but not for the DS4, and nothing warns you before it dies mid-match.
- 💡 **"Which controller is which?"** With two controllers on the desk, both glowing blue, you end up guessing.
- 🔌 **"Why is it still on?"** On a PC, a DS4 over Bluetooth stays on after you stop playing, and the only way to turn it off is holding the PS button for 10 seconds.
- 🛠️ **"Do I really need a driver for this?"** The big tools are built for remapping and emulation. That means a virtual controller driver, a runtime, and sometimes hiding your real controller. I only wanted to look at my controller and change its color.

So I built the tool I was missing: **light, driver-free, and focused on the controller itself.**

## Features

| | Feature | What you get |
|---|---|---|
| 🔋 | **Battery** | Percent, raw level and charge status: on battery, charging or full |
| 🎮 | **Live buttons** | Face buttons, D-pad with diagonals, L1/R1/L2/R2 with analog travel, L3/R3, Share, Options, PS, touchpad click |
| 🕹️ | **Sticks** | Live position of both sticks, so you can spot drift at a glance |
| 🌈 | **Light bar** | Presets or any RGB color, with a brightness slider, over USB or Bluetooth |
| 👥 | **Several controllers** | One tab per controller, grouped by generation (PS4 / PS5). Cable plus Bluetooth on the same controller still shows as one tab |
| 🎨 | **Distinct colors** | Each controller gets its own color, starting at 10% brightness to save battery. A color another controller already uses is locked |
| ✦ | **Blink to find** | Blinks the selected controller's light bar for two seconds |
| ⏻ | **Power off** | Turn a Bluetooth controller off from the app, or automatically after 5–60 idle minutes. Stick drift and trigger noise don't keep it awake |
| 🟠 | **Charging glow** | While a controller charges, its light bar pulses orange like on a PS4, and your color comes back when it reads 100% |
| 🔔 | **Full charge** | One Windows notification when a charging controller reaches 100% |
| 🪫 | **Low battery** | A Windows notification, plus an optional light bar blink, at 30%, 20% or 10%. You pick the level |
| 💾 | **Remembers** | Each controller's color and brightness (by its MAC address) and your preferences |
| 🔁 | **Plug and forget** | Finds controllers on its own and reconnects when they drop or switch between cable and Bluetooth |

## MexaPad and the other tools

MexaPad doesn't try to replace anything. It covers a different job, and it can run next to the tools you already use.

| Tool | Best for | What it involves |
|---|---|---|
| **[DS4Windows](https://github.com/schmaldeo/DS4Windows)** | Games that only understand Xbox controllers, remapping, macros, gyro aiming, touchpad as a mouse | Emulates a virtual controller through a driver (ViGEmBus), needs the .NET Desktop Runtime |
| **Steam Input** | Per-game layouts and light bar settings inside Steam games | Steam has to be running; it takes over the controller while it does |
| **MexaPad** | Battery, charge status, live input check, light bar colors, power off, low battery alerts | Nothing to install beyond Python and one library. No driver, no emulation, no hidden devices |

**Pick DS4Windows** when a game needs an Xbox controller, or when you want to remap. **Pick MexaPad** when your games already support the DS4 (most do today, often through Steam) and you just want to see and manage the controller. Plenty of people will want both.

> [!NOTE]
> If DS4Windows hides your real controller (its exclusive mode or HidHide), no other app can read it, MexaPad included. Let MexaPad through, or turn hiding off, and both tools see the controller.

## Quick start (Windows)

You need **Python 3.12 or newer** ([python.org](https://www.python.org/downloads/)).

1. Download this repository (**Code → Download ZIP**) and unzip it, or clone it with git.
2. Open PowerShell in the project folder and run:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m mexapad
   ```

3. Connect a controller:
   - **Cable:** plug in a micro USB cable that carries data (some only charge).
   - **Bluetooth:** hold **Share + PS** until the light bar flashes quickly, then pair it in *Windows Settings → Bluetooth & devices*.

The window finds the controller by itself within a couple of seconds.

## User guide

### Reading the window

- **Sidebar:** one tab per controller, with its light bar color, connection, a battery icon and its percent. A ⚡ bolt means it is on a cable.
- **Battery card:** percent, raw level, and charge status. *Charging* turns into *Charged* when it's full.
- **Live buttons:** each button lights up while you press it. L2 and R2 also show how far they are pressed.
- **Sticks:** the dot follows each stick. At rest a healthy stick sits close to `128, 128`. If it wanders without you touching it, that's drift.

### Changing the light bar

1. Pick a preset, or type an RGB value.
2. Move the brightness slider. Lower brightness means more battery life.
3. Click **Apply color**.

A preset with a number badge is already in use by that controller. MexaPad locks it so two controllers never look the same.

### Finding a controller

Click **Blink to find ✦**: that controller's light bar blinks for two seconds.

### Powering off

- **Power off** turns off the selected controller. It only works over Bluetooth: on a cable, USB keeps powering the controller.
- **Auto power off** (sidebar) turns a controller off after the idle time you choose. Leave the window open for this to work.

### Settings

The settings in the sidebar apply to **all controllers**. Auto power off and the low battery warning only matter on battery, over Bluetooth: when every controller is plugged in, they dim and a note explains why. Your choices stay saved.

### Charging

- **Pulse orange while charging:** the light bar pulses orange while the controller charges, then returns to your color when the battery reads 100%. Without MexaPad the DS4 just turns its light bar off when the charge completes; MexaPad sets your color again either way.
- **Notify when fully charged:** one notification each time a charging controller reaches 100%, even if the DS4 keeps topping up before it reports full.

### Low battery alerts

Choose the level in **Low battery** (sidebar): *Off*, *30%*, *20%* or *10%*. When a controller on battery reaches it, you get one Windows notification per discharge. With **Blink the light bar too**, the light bar also blinks so you notice it mid-game.

> [!TIP]
> On battery the DS4 reports its charge in 10% steps, so the alert fires when it reaches the level you chose.

### Other modes

```powershell
python -m mexapad --terminal        # live state in the terminal
python -m mexapad --color 7C5CFF    # set the light bar of the first controller and exit
python -m mexapad --debug           # log connections and light bar writes to debug.log
```

Settings live in `%APPDATA%\MexaPad\settings.json`, and the debug log goes next to them.

## Supported controllers

| Controller | Status |
|---|---|
| DualShock 4 v1 (`CUH-ZCT1`, `0x05C4`) | ✅ Supported |
| DualShock 4 v2 (`CUH-ZCT2`, `0x09CC`) | ✅ Supported |
| Sony USB wireless adapter (`0x0BA0`) | ✅ Supported |
| DualSense (`0x0CE6`) and DualSense Edge (`0x0DF2`) | 🚧 Detected and listed in the PS5 group, not read yet. See the [roadmap](#roadmap) |

## Roadmap

### DualSense support (PS5)

The app is already split so a new controller is a new protocol module. Here is the plan, so it doesn't get lost:

1. **Read input.** Parse the DualSense input report over USB (`0x01`) and Bluetooth (`0x31`): buttons, sticks, triggers, battery level and charge status.
2. **Battery mapping.** The DualSense reports its level and charge state in one status byte. Map it to the same `ControllerState`, so the battery card, the alerts and the auto power off work as they are.
3. **Light bar.** Build its output report: `0x02` over USB, `0x31` over Bluetooth with a CRC-32, the same idea as the DS4.
4. **Identity.** Read the MAC over USB (feature report `0x09`) so cable and Bluetooth merge into one tab, like the DS4.
5. **Charging glow and full charge notification** for the DualSense too: they already work for the DS4.
6. **Test on real hardware** before calling it supported. The report layouts come from public documentation and the Linux `hid-playstation` driver, and each one is checked against a real controller.

### Ideas for later

- 📈 **Battery history:** a small chart of each session and an estimate of the time left.
- 🧰 **System tray:** keep MexaPad running in the tray and see battery levels from there.
- 🩺 **Diagnostics:** rumble test, touchpad and gyro view, and a stick drift check.
- 🎨 **Skins:** change the look of the app with themes.
- 🔊 **Custom sounds:** your own sounds for the alerts. Yes, your low battery warning can be a meme.

Got an idea? Open an issue.

## Known limitations

- **Steam Input** takes over the controller: it can reset the light bar and opens Big Picture on the PS button. Close Steam, or turn off *PlayStation Controller Support* in *Steam → Settings → Controller*.
- **Battery percent is approximate.** The controller reports a level, not a percent. MexaPad uses the same mapping as the Linux `hid-sony` driver: on battery the level goes 0–9, on cable 0–10 while charging, and 11 when full.
- **Brightness** isn't a real DS4 setting: MexaPad dims the RGB values, so very low brightness also shifts the color a little.
- **The light bar color isn't stored on the controller.** It resets when the controller turns off, and MexaPad sets it again the next time it sees that controller.
- **Power off only works over Bluetooth.** MexaPad drops the Bluetooth link (`IOCTL_BTH_DISCONNECT_DEVICE`) and the controller shuts itself down, the same way it does on a PS4.
- **Distinct colors only cover colors MexaPad applied.** The controller can't report a color another app set.
- **Notifications show "Windows PowerShell" as the sender.** MexaPad borrows its app ID to show a toast without an installer. Only the icon is MexaPad's.
- **Xbox controllers aren't supported.** They estimate charge from battery voltage, and rechargeable packs fool that estimate. No app can read a more accurate level.

## Under the hood

```
discovery → manager → worker (one per controller) → ds4.parse_report → ControllerState → gui / terminal_view
 (group by MAC)  (tabs, colors)   (HID thread)            (bytes)          (neutral model)   (presentation)
```

- `ds4.py` turns raw input reports into a `ControllerState`. USB sends report `0x01`; Bluetooth sends `0x11` with the same layout shifted by two bytes.
- `lightbar.py` builds output reports: `0x05` over USB, `0x11` over Bluetooth with a CRC-32 at the end.
- `discovery.py` groups HID interfaces into physical controllers by MAC: the Bluetooth serial number, or feature report `0x81` over USB.
- `manager.py` keeps one worker, one name and one color per controller. `colors.py` decides when two colors are too close, using a perceptual distance.
- `worker.py` owns one HID session on a background thread and sends events to the UI. `idle.py` decides when a controller has been left alone.
- `bluetooth.py` powers a controller off. `battery_alerts.py` sends the low battery notification. `settings.py` saves colors and preferences atomically.
- `tools/peek.py` prints raw reports, which helps when mapping a new controller.

The whole thing is plain Python: `tkinter` for the window, `hidapi` to talk to the controller, and `ctypes` for the two Windows calls (Bluetooth power off and the taskbar identity). There are no other dependencies.

## Development

```powershell
pip install -r requirements-dev.txt
python -m pytest
python -m mypy
```

- `typings/hid.pyi` is a hand-written type stub: `hidapi` is a compiled module without type information.
- The app icon and this README's banner are drawn in code with Pillow: `python tools/make_icon.py` and `python tools/make_banner.py`.

## License

MIT © 2026 [Zevaken](https://zevaken.com/en/)

MexaPad is an independent project and isn't affiliated with or endorsed by Sony Interactive Entertainment. DualShock and DualSense are trademarks of Sony Interactive Entertainment.
