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

### Install (recommended)

1. Open the **Releases** page of this repository and download `MexaPad-x.y.z-setup.exe`.
2. Run it. It installs for your user only, so it doesn't ask for admin rights, and adds MexaPad to the Start menu.
3. Windows SmartScreen may say *"Windows protected your PC"*: the installer isn't code-signed yet ([planned](docs/releasing.md#code-signing-planned)). Click **More info → Run anyway**.

Prefer no installer? Download `MexaPad-x.y.z-portable.zip`, unzip it anywhere and run `MexaPad.exe`. Notifications then show "Windows PowerShell" as the sender (see [Troubleshooting](#troubleshooting)).

To uninstall: *Windows Settings → Apps → Installed apps → MexaPad → Uninstall*. Your settings stay in `%APPDATA%\MexaPad`; delete that folder too for a clean removal.

### Run from source

You need **Python 3.12 or newer** ([python.org](https://www.python.org/downloads/)).

1. Download this repository (**Code → Download ZIP**) and unzip it, or clone it with git.
2. Open PowerShell in the project folder and run:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m mexapad
   ```

### Connect a controller

- **Cable:** plug in a micro USB cable that carries data (some only charge).
- **Bluetooth:** hold **Share + PS** until the light bar flashes quickly, then pair it in *Windows Settings → Bluetooth & devices*.

The window finds the controller by itself within a couple of seconds.

## User guide

### 1. A tour of the window

![The MexaPad window with numbered areas](docs/manual/window-tour.png)

| # | Area | What it tells you |
|:-:|---|---|
| **1** | **Controller tabs** | One tab per controller, grouped by PS4 / PS5. The dot is its light bar color, then the connection, a battery icon and the percent. A green ⚡ means it's on a cable. |
| **2** | **Power off · Blink to find** | Turn the controller off, or blink its light bar for two seconds so you know which one it is. |
| **3** | **Battery** | Percent, raw level and charge status. See [Battery and charging](#2-battery-and-charging). |
| **4** | **Live buttons** | Each button lights up while you hold it. L2 and R2 also show how far you pressed them. |
| **5** | **Light bar** | Pick the color and brightness. See [Changing the light bar](#3-changing-the-light-bar). |
| **6** | **Sticks** | The dot follows each stick, with its X / Y position. |
| **7** | **Settings** | Auto power off, low battery warning and charging options. They apply to **all** controllers. |

> [!TIP]
> **Checking for stick drift:** let go of both sticks. A healthy stick rests close to `128, 128`. If the numbers keep moving while you don't touch it, the stick drifts.

### 2. Battery and charging

![Battery card: on battery, charging and charged](docs/manual/battery-states.png)

| Status | When you see it | The light bar |
|---|---|---|
| **On battery** | No cable. The level goes from 0 to 9, in 10% steps. | Your color |
| **⚡ Charging** | Cable connected, level 0 to 10. | Pulses orange until it reads 100% (if *Pulse orange while charging* is on) |
| **⚡ Charged** | The controller reports level 11: the battery is full. | Your color again |

<img src="docs/manual/charging-glow.png" align="right" width="260" alt="Light bar card while charging">

**Charging glow.** While a controller charges, its light bar pulses orange, like a PS4 charging a controller in rest mode. At 100% your color comes back.

**Full charge notification.** With *Notify when fully charged* on, Windows tells you once per charge that the controller is full and you can unplug it.

**Why MexaPad sets your color again.** When the charge completes, the DS4 turns its own light bar off. MexaPad notices and puts your color back.

> [!NOTE]
> The **raw status byte** is what the controller actually sends: the low digit is the level and `1` in front means a cable. `0x06` = level 6 on battery, `0x1b` = level 11 on a cable. Handy when you report a bug.

<br clear="right">

### 3. Changing the light bar

<img src="docs/manual/light-bar.png" align="right" width="300" alt="Light bar card with numbered steps">

1. **Pick a preset**, or
2. **type an exact RGB** value (0–255 each).
3. **Set the brightness.** Lower brightness means longer battery life. New colors start at 10%.
4. Click **Apply color**.

The preview at the top shows the result before you apply it.

**Locked presets.** A preset with a number badge is already used by that controller, so you can't pick it. Each controller keeps its own color, and you always know which one you're holding.

**Saved per controller.** MexaPad remembers each controller's color and brightness by its MAC address, and sets them again every time it sees that controller, over cable or Bluetooth.

<br clear="right">

### 4. Finding and turning off a controller

| Button | What it does | Works over |
|---|---|---|
| **Blink to find ✦** | Blinks that controller's light bar for two seconds, then returns to its color. | USB and Bluetooth |
| **Power off ⏻** | Turns the controller off, the same way a PS4 does. | Bluetooth only: on a cable, USB keeps it powered |

### 5. Settings

<table>
<tr>
<td width="50%" align="center"><img src="docs/manual/settings.png" width="220" alt="Settings in the sidebar"><br><sub>On battery: every option is active.</sub></td>
<td width="50%" align="center"><img src="docs/manual/settings-on-cable.png" width="220" alt="Settings dimmed when every controller is on a cable"><br><sub>Every controller on a cable: battery options dim.</sub></td>
</tr>
</table>

| Setting | Choices | Default | Notes |
|---|---|---|---|
| **Auto power off** | Never, 5, 10, 15, 30 or 60 idle minutes | 10 min | Stick drift and trigger noise don't count as use. Keep the window open for it to work. |
| **Low battery** | Off, 30%, 20%, 10% | 20% | One Windows notification per discharge. |
| **Blink the light bar too** | on / off | on | The light bar also blinks at low battery, so you notice it mid-game. |
| **Pulse orange while charging** | on / off | on | See [Battery and charging](#2-battery-and-charging). |
| **Notify when fully charged** | on / off | on | One notification per charge. |
| **Check for updates** | on / off | on | See [Updates](#updates). |

Auto power off and low battery only matter **on battery, over Bluetooth**. When every controller is on a cable, they dim and a note explains why. Your choices stay saved.

### Updates

When MexaPad opens, it asks GitHub once for the latest published release. If there is a newer one, a purple pill at the bottom of the window says **"MexaPad x.y.z is available · Download"**. It pulses three times when it appears, then stays with a slowly breathing dot. Click it to open the release page, then run the new installer: it updates MexaPad in place and keeps your settings.

MexaPad **never downloads or installs anything by itself**. The check is one request to `api.github.com` with no personal data; if you're offline it just stays quiet. Turn it off with **Check for updates**.

### 6. Command line

| Command | What it does |
|---|---|
| `python -m mexapad` | Opens the window |
| `python -m mexapad --terminal` | Shows the live state in the terminal, no window |
| `python -m mexapad --color 7C5CFF` | Sets the first controller's light bar and exits |
| `python -m mexapad --debug` | Also logs every light bar write to `mexapad.log` |

| File | Where |
|---|---|
| Settings | `%APPDATA%\MexaPad\settings.json` |
| Log | `%APPDATA%\MexaPad\mexapad.log` (always on; rotates at 1 MB, three files at most) |

The log is always written, with or without `--debug`: each start, controllers found, lost and reconnected, light bar colors, setting changes, the update check, and every error with its traceback. Each line has the run's session id in brackets and the controller's address, so you can follow one run and one controller from start to end. `--debug` only adds the fine detail.

## Privacy

MexaPad collects nothing and has no account. It talks to the network for one thing only: when **Check for updates** is on, it asks `api.github.com` once per start for the latest release. GitHub sees your IP address and the app version, as with any web request; nothing else is sent. Turn it off with **Check for updates**. The log (`mexapad.log`) and settings stay on your PC.

## Using MexaPad with Steam

Steam has its own controller layer, **Steam Input**. It works fine next to MexaPad, but it can take over two things: the **light bar** and the **PS button**. Pick the setup that matches how you play.

| You want… | Do this |
|---|---|
| Your MexaPad color in every game, Steam Input only where it's needed | [Setup A](#setup-a-recommended-steam-input-only-when-a-game-needs-it) (recommended) |
| Steam Input in every game, and Steam decides the light bar | [Setup B](#setup-b-steam-input-everywhere) |
| No Steam at all | Nothing to set up: just close Steam |

> [!NOTE]
> Steam renames its menus from time to time. If a name below doesn't match yours exactly, look for the closest one in **Steam → Settings → Controller**.

### Setup A (recommended): Steam Input only when a game needs it

Most modern games understand the DS4 on their own. With this setup they talk to the controller directly, and Steam only steps in for games that don't support it.

1. Open **Steam → Settings → Controller**.
2. Set **PlayStation controller support** to **Enabled in games without support**.
3. Turn off **Guide button focuses Steam**, so the PS button doesn't open Steam or Big Picture.
4. In MexaPad, set your color and click **Apply color**.

✅ **Check:** start a game with native DS4 support. Your light bar keeps the MexaPad color and the PS button doesn't open Steam.

### Setup B: Steam Input everywhere

If you use Steam's layouts in every game, Steam also controls the light bar while a game runs.

1. In **Steam → Settings → Controller**, set **PlayStation controller support** to **Enabled**.
2. Set the color Steam uses in **Calibration & advanced settings → LED settings** (older versions: click the controller under *Detected controllers*).
3. After you close the game, click **Apply color** in MexaPad to get your color back.

MexaPad keeps showing battery, buttons and sticks the whole time: reading the controller doesn't fight with Steam.

### Turn Steam Input off for one game

Right-click the game in your library → **Properties → Controller** → **Disable Steam Input**. That game then talks to the controller directly. Some games only notice the change after a restart.

### Steam troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| The light bar changes color when a game starts | Steam Input applies its own LED settings | [Setup A](#setup-a-recommended-steam-input-only-when-a-game-needs-it), or set the color in Steam's LED settings |
| The PS button opens Steam or Big Picture | *Guide button focuses Steam* is on | Turn it off in **Steam → Settings → Controller** |
| The PS button also opens the Xbox Game Bar | Windows has its own controller shortcut | **Windows Settings → Gaming → Game Bar** → turn off *Allow your controller to open Game Bar* |
| A game sees the controller twice, or as an Xbox controller | Steam Input or DS4Windows is emulating a second controller | Use one of them per game. [Disable Steam Input](#turn-steam-input-off-for-one-game) for that game, or close DS4Windows |

## Troubleshooting

| Problem | Try this |
|---|---|
| **"No controller found"** | Over Bluetooth, pair it first: hold **Share + PS** until the light bar flashes, then pair in *Windows Settings → Bluetooth & devices*. Over USB, try another cable: some only charge. |
| **The controller shows up, but nothing moves** | Another app may hide it (DS4Windows' exclusive mode or HidHide). Let MexaPad through, or turn hiding off. |
| **My color goes away** | Steam Input probably changed it: see [Using MexaPad with Steam](#using-mexapad-with-steam). The color is also lost when the controller turns off; MexaPad sets it again when the controller comes back. |
| **Power off does nothing** | It only works over Bluetooth. On a cable, USB keeps the controller powered. |
| **The battery jumps 10% at a time** | That's the controller: on battery it reports its level in 10% steps. |
| **Notifications say "Windows PowerShell"** | Without the installer's Start menu shortcut, MexaPad borrows that app ID to show notifications. The icon is MexaPad's. Install with the setup file and they show "MexaPad". |
| **Something else is off** | Attach `%APPDATA%\MexaPad\mexapad.log` to an issue: it is always on. For light bar problems, reproduce it once more with `python -m mexapad --debug` (installed copy: `MexaPad.exe --debug` from `%LOCALAPPDATA%\Programs\MexaPad`). |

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

| Limitation | Why | What it means for you |
|---|---|---|
| **Battery percent is approximate** | The controller reports a level, not a percent. MexaPad uses the Linux `hid-sony` mapping: 0–9 on battery, 0–10 while charging, 11 when full. | Expect 10% steps. |
| **Brightness is simulated** | The DS4 has no brightness setting, so MexaPad dims the RGB values. | Very low brightness shifts the color a little. |
| **The color isn't stored on the controller** | It resets when the controller turns off. | MexaPad sets it again the next time it sees that controller. |
| **Power off needs Bluetooth** | MexaPad drops the Bluetooth link (`IOCTL_BTH_DISCONNECT_DEVICE`) and the controller shuts itself down, like on a PS4. | On a cable the controller stays on. |
| **Distinct colors only know MexaPad's colors** | The controller can't report a color another app set. | Steam or DS4Windows colors aren't checked. |
| **Steam Input can take over** | Steam sets the light bar and grabs the PS button. | See [Using MexaPad with Steam](#using-mexapad-with-steam). |
| **No Xbox controllers** | They estimate charge from voltage, and rechargeable packs fool that estimate. | No app can read a more accurate level. |

## Under the hood

```mermaid
flowchart LR
    HID[("Controller<br>USB / Bluetooth")] --> D[discovery<br><sub>groups interfaces by MAC</sub>]
    D --> M[manager<br><sub>tabs, names, colors</sub>]
    M --> W[worker<br><sub>one HID thread per controller</sub>]
    W --> P[ds4.parse_report<br><sub>bytes → ControllerState</sub>]
    P --> UI[gui / terminal_view]
    UI -- color, power off --> M
    W -- lightbar report --> HID
```

| Module | Job |
|---|---|
| `ds4.py` | Turns input reports into a neutral `ControllerState`. USB sends `0x01`; Bluetooth sends `0x11` with the same layout two bytes later. |
| `lightbar.py` | Builds output reports: `0x05` over USB, `0x11` over Bluetooth with a CRC-32 at the end. |
| `discovery.py` | Groups HID interfaces into physical controllers by MAC: the Bluetooth serial number, or feature report `0x81` over USB. |
| `manager.py` · `colors.py` | One worker, name and color per controller. Two colors are "too close" by perceptual distance. |
| `worker.py` · `idle.py` | Owns one HID session on a background thread, sends events to the UI, and notices when a controller is left alone. |
| `bluetooth.py` · `battery_alerts.py` · `settings.py` | Bluetooth power off, notifications, and settings saved atomically. |
| `tools/peek.py` | Prints raw reports: handy when mapping a new controller. |

Plain Python: `tkinter` for the window, `hidapi` to talk to the controller, and `ctypes` for two Windows calls (Bluetooth power off and the taskbar identity). No other dependencies.

## Development

```powershell
pip install -r requirements-dev.txt
python -m pytest
python -m mypy
```

| Tool | What it does |
|---|---|
| `typings/hid.pyi` | Hand-written type stub: `hidapi` is a compiled module without type information. |
| `tools/make_icon.py` | Draws the app icon with Pillow. |
| `tools/make_banner.py` | Draws this README's banner. |
| `tools/make_lab_image.py` | Draws the 1920×1080 image for the ZEVAKEN Lab card on zevaken.com. |
| `tools/make_social_image.py` | Draws the 1280×640 social preview uploaded to the GitHub repository. |
| `packaging/` | PyInstaller spec and Inno Setup script for the Windows build. See [docs/releasing.md](docs/releasing.md). |
| `tools/make_screenshots.py` | Opens the real window with simulated controllers and captures the manual images in `docs/manual/`. Keep the top-left of the screen clear while it runs. |

## License

MIT © 2026 [Zevaken](https://zevaken.com/en/)

MexaPad is an independent project and isn't affiliated with or endorsed by Sony Interactive Entertainment. DualShock and DualSense are trademarks of Sony Interactive Entertainment.
