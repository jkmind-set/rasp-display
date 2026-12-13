# rasp-display

Modular **480×320** touchscreen display app for **Raspberry Pi 5** (Debian Bookworm / Xorg + Firefox Kiosk):

1. **Photo Frame** — Full-bleed crossfade slideshow backed by an `rclone` Google Drive folder (`~/Pictures/frame`), with EXIF orientation fix, cached resizing for smooth rendering, swipe left/right gestures, tap HUD, optional corner clock/weather pill, and on-demand **Sync Google Drive** button.
2. **Info Dashboard** — Crisp 480×320 layout with live clock, free Open-Meteo weather (no API key needed), rotating RSS/Atom headlines, and Pi CPU temperature / photo count telemetry.
3. **Smart Home / IoT Control Panel** — 3×2 tactile touch tile grid that works in Demo Mode out of the box and supports **Home Assistant** REST API entities and **HTTP Webhooks** (ESPHome, Tasmota, Shelly, Node-RED).
4. **Display Settings** — Software brightness dimmer + Night Mode schedule (ideal since `/sys/class/backlight/` is not exposed on this display), slideshow speed, fit/fill mode, and idle auto-return to Photo Frame.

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

Open `http://127.0.0.1:8000` in your browser. On desktop monitors, the UI automatically opens in a **480×320 preview frame** with `1× / 1.5× / 2×` zoom buttons and uses `./sample_photos` automatically when `~/Pictures/frame` isn't present.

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

---

## PiScreen 3.5" SPI Display & Touch Notes

Tested on Raspberry Pi 5 (Debian Bookworm / Xorg) with a 480×320 SPI touchscreen (`dtoverlay=piscreen,speed=18000000,drm` + `ADS7846` touch controller on `spi0.1`):

- **Touch calibration (inverted Y-axis):** Copy the included Xorg `libinput` calibration file and reboot (or apply live with `xinput`):
  ```bash
  sudo cp ~/rasp-display/pi/99-touch-calibration.conf /etc/X11/xorg.conf.d/99-touch-calibration.conf
  ```
  See comments inside `pi/99-touch-calibration.conf` for alternative `TransformationMatrix` values (invert X, invert X+Y, 90° CW/CCW).
- **Firefox Kiosk on 16-bit Xorg:** SPI DRM displays commonly run Xorg at `Depth 16` (RGB565), where modern Chromium renders a blank white window. `pi/kiosk.sh` automatically launches `firefox` / `firefox-esr` with `--kiosk` and `MOZ_USE_XINPUT2=1`.
- **Keep `ken_burns` disabled on SPI displays:** Because the LCD (`spi0.0`) and `ADS7846` touchscreen (`spi0.1`) share the `spi0` bus, continuous 60fps CSS zoom animations saturate SPI DMA and stall Xorg input. `ken_burns` defaults to `false` for crisp, low-CPU responsiveness.
