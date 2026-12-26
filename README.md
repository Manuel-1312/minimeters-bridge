```
MINIMETERS-BRIDGE(8)      Manuel-1312 field tools       MINIMETERS-BRIDGE(8)

minimeters-bridge - real-time audio metering streamed over a local websocket
```

# minimeters-bridge

Real-time audio metering for a Spotify ([Spicetify](https://spicetify.app)) visualizer.
It captures the system output (the same source as MiniMeters' *Default Output Capture*),
computes broadcast-grade measurements and streams them over a local WebSocket
(`ws://127.0.0.1:8985`) so a Spicetify custom app can draw them.

Windows and macOS (and Linux) are supported. On Windows it uses the WASAPI loopback of the
default output device; on macOS/Linux it reads an input device that carries the system
output (see [Capture setup](#capture-setup)).

```
 system output ──> capture ──> bridge.py ──> ws://127.0.0.1:8985 ──> RealMeters
 (WASAPI loopback /           FFT, LUFS,     Float32 frames,          (Spicetify)
  BlackHole / monitor)        peak, scope    60 fps
```

![MiniMeters visualizer](visualizer/demo.gif)

Because it reads the **actual audio** (not Spotify's precomputed analysis), the numbers are
real: a −20 dBFS, 997 Hz tone reads −20.0 LUFS and −20.0 dBTP at every sample rate from
44.1 to 192 kHz. `tests/` checks it on each push.

## Install (Windows)

1. On this page, click the green **Code** button, then **Download ZIP**.
2. Right-click the ZIP and choose **Extract All**.
3. Open the extracted folder and double-click **`Install MiniMeters Bridge.bat`**.

No administrator rights are needed. If Python 3.12 is missing it is installed
automatically **for your user only** (via winget; your existing Python is left untouched).
Everything is placed under `%LOCALAPPDATA%\MiniMetersBridge`, and the bridge starts about
30 seconds after each logon, listening **only on `127.0.0.1`** (localhost). A console window
shows plain-English progress and stays open so you can read the result. It ends with
`MiniMeters bridge is running on ws://127.0.0.1:8985`.

To remove everything later, double-click **`Uninstall MiniMeters Bridge.bat`**.

> The install scripts are short, readable, and MIT-licensed; the bridge binds only to
> localhost (nothing internet-facing) and refuses web pages: the only browser origin it
> accepts is Spotify's. Because they are unsigned, Windows SmartScreen may
> show an "unknown publisher" note the first time.

After it's running, finish the Spotify side by following [`visualizer/README.md`](visualizer/).

<details>
<summary>Command line</summary>

One-liner (downloads and runs the same `install.ps1` you can read in this repo):

```powershell
irm https://raw.githubusercontent.com/Manuel-1312/minimeters-bridge/main/get.ps1 | iex
```

Manual / developer path:

```powershell
pip install -r requirements.txt
python bridge.py          # foreground, logs to bridge.log
python test_client.py 3   # read 3 s of frames
powershell -ExecutionPolicy Bypass -File install.ps1   # register the logon task
```

</details>

## Install (macOS / Linux)

Python 3.12+:

    pip install -r requirements.txt

numpy, scipy and websockets everywhere, plus the platform's capture backend:
pyaudiowpatch + pycaw + comtypes on Windows, [sounddevice](https://python-sounddevice.readthedocs.io)
(PortAudio) on macOS/Linux. `requirements.txt` picks the right ones by platform marker.

**macOS, one command**, from the extracted folder:

    bash install-macos.sh      # remove later with: bash uninstall-macos.sh

It needs Python 3.10+ (`brew install python@3.12`) and the Xcode Command Line Tools
(`xcode-select --install`). It installs the bridge under `~/Library/Application Support/MiniMetersBridge`
as a small background app (*MiniMetersBridge*) started at login, and asks macOS for audio input
permission once: click **Allow**. You still create the Multi-Output Device yourself (step 2 below).

### Capture setup

**macOS.** macOS has no native loopback, so you need a virtual audio driver and you have to
send the output to it:

1. Install one, e.g. [BlackHole](https://existential.audio/blackhole/):

       brew install --cask blackhole-2ch

2. Open *Audio MIDI Setup* → **+** → *Create Multi-Output Device*, and tick both your real
   output (speakers/headphones) and *BlackHole 2ch*. Select that Multi-Output Device as the
   system output, so you keep hearing the audio while BlackHole receives a copy.
   Tip: in a Multi-Output Device, set your real output as the **Primary** device (the
   *Master Device* column) and tick *Drift Correction* on the others.
3. macOS gates every input device, virtual ones included, behind the microphone permission;
   without it the capture opens fine but reads pure silence. With the installer the permission
   belongs to *MiniMetersBridge*; running `python bridge.py` by hand, to your terminal app.
   A plain Python started in the background (e.g. your own `launchd` agent) cannot get it.
   That is why the installer wraps it in an app.

With a Multi-Output Device the macOS volume slider is disabled. Use the volume in Spotify,
or set the level on the real output inside *Audio MIDI Setup*. This does not affect the
measurements: BlackHole always receives the signal at full scale.

**Linux.** The monitor source of the default output (PulseAudio/PipeWire) is picked
automatically if `--list-devices` shows it (`<output>.monitor` or `Monitor of…`); otherwise
point the `pulse` device at the monitor:

    PULSE_SOURCE="$(pactl get-default-sink).monitor" python bridge.py -d pulse

The device is auto-detected among the known loopback drivers (BlackHole, Loopback,
Soundflower, Background Music, VB-Cable, PulseAudio monitors). Override it by name or index
if the guess is wrong:

    python bridge.py --list-devices      # lists the available input devices
    python bridge.py -d "BlackHole 2ch"  # by name (substring) or index
    MINIMETERS_DEVICE="BlackHole 2ch" python bridge.py   # same, via the environment

### Run

    python bridge.py            # logs to bridge.log
    python test_client.py 3     # reads 3 s of frames and prints a summary

If the meters sit at −120 LUFS with the music playing, the bridge is capturing a silent
device: check the setup above (`bridge.log` records which device it opened).

On macOS, `install-macos.sh` sets up auto-start for you.

## What it computes (60 fps by default, ~9 KB/frame)

| Measurement | Method |
|---|---|
| Spectrum | FFT 8192 (Hann) on the Mid channel → 512-bin Mel spectrum (20 Hz–20 kHz), dominant peak with parabolic interpolation |
| Loudness | EBU R128 / ITU-R BS.1770: momentary (400 ms), short-term (3 s), integrated with gating (−70 abs / −10 rel), LRA |
| Peak and correlation | True peak L/R (4× oversampling), sample peak, total and per-band correlation (low < 250 Hz, mid 250–4000, high > 4 kHz) |
| Oscilloscope | Pitch-triggered (autocorrelation), f0 + confidence |
| Vectorscope | 192 (L, R) pairs per band |

On Windows it undoes the endpoint master volume (the loopback arrives post-volume). On
macOS/Linux there is nothing to undo: what reaches the virtual device is already
pre-volume, so the readings are independent of the slider either way.

The frame rate is the `FPS` constant in `bridge.py` (60 by default; 30 is plenty if you
want less CPU). It uses roughly 10–20 % of one core. The `reset` WebSocket message resets
integrated LUFS, and the bridge reopens itself automatically if the default output device
changes (Windows and Linux, unless you chose a device) or the capture stops or delivers no data for 3 s (macOS/Linux).

## Frame layout

See the docstring at the top of `bridge.py`. Float32 little-endian: a 32-value header,
then 512 Mel bins, 512 oscilloscope samples and a 3×192×2 vectorscope block.

## The visualizer (frontend)

This repo is just the audio **bridge** (the backend). The on-screen meters are **RealMeters**,
a separate Spicetify frontend:

- Install **RealMeters** from the Spicetify Marketplace (Extensions tab), then
  open it from the button in the now-playing bar.
- Source: [Manuel-1312/realmeters-spotify](https://github.com/Manuel-1312/realmeters-spotify)
  (also available there as a custom app with a dedicated sidebar page).

RealMeters needs this bridge running for data. The renderer began as one for
**[Konsl's spicetify-visualizer](https://github.com/Konsl/spicetify-visualizer)** (MIT); a
copy of that renderer is kept in [`visualizer/`](visualizer/) for reference.

## License

MIT. See [LICENSE](LICENSE).

<sub>Manuel Sánchez Brito · Murcia · 2026 · binds to 127.0.0.1 only</sub>
