#!/usr/bin/env bash
set -euo pipefail

export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"

# Disable X11 screen blanking / DPMS so the display stays awake
xset s off 2>/dev/null || true
xset -dpms 2>/dev/null || true
xset s noblank 2>/dev/null || true

# Stop legacy feh slideshow or previous kiosk browser instances if running
pkill -f "feh.*Pictures/frame" 2>/dev/null || true
pkill -x chromium 2>/dev/null || true
pkill -x firefox 2>/dev/null || true
pkill -x firefox-esr 2>/dev/null || true
sleep 1

# Wait for local FastAPI server to become ready (up to 30s)
for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

# Hide mouse cursor after inactivity if unclutter is installed
if command -v unclutter >/dev/null 2>&1; then
  unclutter -idle 2 -root &
fi

# Prefer Firefox on 16-bit RGB565 SPI Xorg displays (Chromium renders blank white at depth 16)
FIREFOX="$(command -v firefox || command -v firefox-esr || true)"
if [ -n "$FIREFOX" ]; then
  export MOZ_USE_XINPUT2=1
  PROFILE_DIR="$HOME/.cache/rasp-display-firefox"
  mkdir -p "$PROFILE_DIR"
  cat > "$PROFILE_DIR/user.js" <<'EOF'
user_pref("browser.sessionstore.resume_from_crash", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);
user_pref("datareporting.policy.firstRunURL", "");
user_pref("browser.tabs.warnOnClose", false);
user_pref("browser.gesture.swipe.left", "");
user_pref("browser.gesture.swipe.right", "");
user_pref("apz.overscroll.enabled", false);
EOF
  exec "$FIREFOX" \
    --kiosk \
    --no-remote \
    --profile "$PROFILE_DIR" \
    http://127.0.0.1:8000
fi

BROWSER="$(command -v chromium-browser || command -v chromium)"
exec "$BROWSER" \
  --kiosk \
  --no-first-run \
  --no-default-browser-check \
  --password-store=basic \
  --window-size=480,320 \
  --window-position=0,0 \
  --noerrdialogs \
  --disable-infobars \
  --disable-session-crashed-bubble \
  --disable-features=TranslateUI \
  --check-for-update-interval=31536000 \
  --overscroll-history-navigation=0 \
  --touch-events=enabled \
  --autoplay-policy=no-user-gesture-required \
  --user-data-dir="$HOME/.cache/rasp-display-chromium" \
  http://127.0.0.1:8000
