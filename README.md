# rasp-display

Modular **480×320** touchscreen display app for **Raspberry Pi 5** (Debian Bookworm / Xorg + Firefox Kiosk):

1. **Photo Frame** — Full-bleed crossfade slideshow backed by an `rclone` Google Drive folder (`~/Pictures/frame`), with EXIF orientation fix, cached resizing for smooth rendering, swipe left/right gestures, tap HUD, optional corner clock/weather pill, ambient TrackMate status pill when the robot is online, and on-demand **Sync Google Drive** button.
2. **Info Dashboard** — Crisp 480×320 layout with live clock, free Open-Meteo weather (no API key needed), rotating RSS/Atom headlines, and Pi CPU temperature / photo count telemetry.
3. **TrackMate Companion Mode** — Wireless companion UI for **[jkmind-set/trackmate-ros2](https://github.com/jkmind-set/trackmate-ros2)** (ROS 2 tracked robot) featuring a SPI-safe Expressive Robot Face (`idle`, `navigating`, `recovering`, `exploring`, `arrived`, `charging ⚡`, `sleepy`), tap-to-flip 3×2 Room Picker + **Find Me** LiDAR room discovery + red **E-STOP**, live `house.pgm` mini-map, automatic priority takeover when TrackMate powers on, auto-return to Photo Frame when TrackMate powers off, and an interactive **Demo Mode**.
4. **Smart Home / IoT Control Panel** — 3×2 tactile touch tile grid that works in Demo Mode out of the box and supports **Home Assistant** REST API entities and **HTTP Webhooks** (ESPHome, Tasmota, Shelly, Node-RED).
5. **Display Settings** — Software brightness dimmer + Night Mode schedule (ideal since `/sys/class/backlight/` is not exposed on this display), slideshow speed, fit/fill mode, and idle auto-return.

Zero Node/npm required — pure Python (FastAPI) backend + modular ES-module web UI.

---

## Local Development & Preview (Windows)

```powershell
git clone https://github.com/jkmind-set/rasp-display.git
cd rasp-display
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser. On desktop monitors, the UI automatically opens in a **480×320 preview frame** with `1× / 1.5× / 2×` zoom buttons and uses `./sample_photos` automatically on Windows/macOS/WSL when `~/Pictures/frame` isn't present.

To preview **TrackMate Companion Mode** locally without the live robot, set `TRACKMATE_DEMO=1` before starting `uvicorn` (or tap the **Robot** tab → **Preview Demo**):

```powershell
$env:TRACKMATE_DEMO = "1"
uvicorn backend.main:app --reload --port 8000
```

Run the backend test suite:

```powershell
pytest -v
```

---

## Deploy to Raspberry Pi

Create a gitignored `deploy.local.json` in the project root (or pass `-PiHost` / `-RemoteDir` directly):

```json
{
  "PiHost": "pi@raspberrypi.local",
  "RemoteDir": "/home/pi/rasp-display"
}
```

From Windows PowerShell:

```powershell
.\deploy.ps1
```

Then run the one-time installer on the Pi:

```powershell
ssh -t -F NUL pi@raspberrypi.local "bash ~/rasp-display/pi/install.sh"
```

For subsequent code updates:

```powershell
.\deploy.ps1 -Restart
```

You can also open or control the display from your phone or PC on your home network at `http://<pi-ip>:8000`.

### Migrating from `feh`
An existing `rclone` cron job (`*/5 * * * * /usr/bin/rclone sync --fast-list gdrive:PhotoFrame ~/Pictures/frame ...`) keeps working unchanged — `rasp-display` automatically detects newly synced photos. Disable any old `feh` autostart entry under `~/.config/autostart/` or `~/.config/lxsession/` before rebooting so only the Firefox kiosk owns the 480×320 screen.

---

## Configuration (`config.json`)

Copy `config.example.json` to `config.json` (created automatically by `pi/install.sh`) to customize:
- **Weather location**: `weather.location_name`, `latitude`, `longitude`, `units` (`celsius` / `fahrenheit`)
- **RSS / Atom feeds**: add any feed URLs under `feeds`
- **Smart Home**:
  - **Home Assistant**: set `smarthome.home_assistant_url` (e.g. `http://homeassistant.local:8123`), `smarthome.home_assistant_token` (or `HA_TOKEN` env var), and set a device's `"type": "home_assistant"` with `"entity_id": "light.living_room"`.
  - **HTTP Webhooks**: set `"type": "webhook"`, `"webhook_on"`, and `"webhook_off"` URLs.
- **TrackMate Companion** (linked with **[jkmind-set/trackmate-ros2](https://github.com/jkmind-set/trackmate-ros2)**):
  - `trackmate.base_url`: URL of TrackMate's `trackmate_api` ROS 2 bridge (e.g. `http://<trackmate-ip>:8090`, or `TRACKMATE_URL` env var).
  - `trackmate.api_token`: optional Bearer token matching `/home/ubuntu/.trackmate_api_token` on TrackMate (or `TRACKMATE_API_TOKEN` env var; masked as `"********"` in `/api/settings`).
  - `trackmate.wake_mode`: `"online"` (default — Robot Face takes priority whenever TrackMate is powered on and returns to Photo Frame ~10 s after TrackMate powers off) or `"moving"` (stay on Photo Frame with a corner pill until TrackMate starts moving or hits low battery).
  - `trackmate.auto_return_seconds`: idle seconds before Rooms/Map flips back to the Robot Face (default `30`).
  - `trackmate.demo_mode`: `false` by default; enables the built-in simulated house/robot when `true`.

---

## TrackMate Integration (`trackmate-ros2`)

`rasp-display` connects over Wi-Fi to the stdlib-only `trackmate_api` ROS 2 node in **[jkmind-set/trackmate-ros2](https://github.com/jkmind-set/trackmate-ros2)** (`src/slam/slam/trackmate_api.py`):

```text
rasp-display (Desk Pi 5 · 480×320)                    TrackMate (ROS 2 Humble · Pi 5)
┌──────────────────────────────────────┐              ┌────────────────────────────────────────┐
│ Firefox Kiosk (Robot Face / Rooms /  │   Wi-Fi      │ trackmate_api (:8090)                  │
│ Mini-Map / Ambient Photo Frame Pill) │◀─HTTP/JSON──▶│  - /api/status, /api/rooms, /api/map   │
│ FastAPI proxy (:8000) + meta cache   │ Bearer POST  │  - /api/go/<room>, /stop, /localize    │
└──────────────────────────────────────┘              └────────────────────────────────────────┘
```

- **Offline-safe polling:** When TrackMate is powered off, the FastAPI backend backs off upstream probes to every 5 s and returns cached `{online: false}` immediately so the display never stalls.
- **Zero room/map drift:** Live rooms and map metadata fetched from TrackMate are cached to `.cache/trackmate_meta.json`, keeping offline and Demo Mode layouts aligned with TrackMate's `house_rooms.yaml` and `house.yaml`.
- **Charging & safety:** Displays a cozy `⚡` charging face and `⚡ XX%` Photo Frame pill when TrackMate detects charger voltage rise, expires stale battery readings cleanly, and exposes 1-tap red **E-STOP** across Face, Room Deck, and Mini-Map views.

---

## PiScreen 3.5" SPI Display & Touch Notes

Tested on Raspberry Pi 5 (Debian Bookworm / Xorg) with a 480×320 SPI touchscreen (`dtoverlay=piscreen,speed=18000000,drm` + `ADS7846` touch controller on `spi0.1`):

- **Touch calibration (inverted Y-axis):** Copy the included Xorg `libinput` calibration file and reboot (or apply live with `xinput`):
  ```bash
  sudo cp ~/rasp-display/pi/99-touch-calibration.conf /etc/X11/xorg.conf.d/99-touch-calibration.conf
  ```
  See comments inside `pi/99-touch-calibration.conf` for alternative `TransformationMatrix` values (invert X, invert X+Y, 90° CW/CCW).
- **Firefox Kiosk on 16-bit Xorg:** SPI DRM displays commonly run Xorg at `Depth 16` (RGB565), where modern Chromium renders a blank white window. `pi/kiosk.sh` automatically launches `firefox` / `firefox-esr` with `--kiosk` and `MOZ_USE_XINPUT2=1`.
- **Keep `ken_burns` disabled on SPI displays:** Because the LCD (`spi0.0`) and `ADS7846` touchscreen (`spi0.1`) share the `spi0` bus, continuous 60fps CSS zoom animations saturate SPI DMA and stall Xorg input. `ken_burns` defaults to `false`, and the TrackMate Robot Face uses discrete low-frequency SVG updates (zero 60fps animation loops) for crisp, low-CPU touch responsiveness.
