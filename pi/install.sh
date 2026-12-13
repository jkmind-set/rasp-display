#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_USER="${USER:-$(whoami)}"
cd "$APP_DIR"

echo "==> Creating Python virtual environment..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

if [ ! -f "$APP_DIR/config.json" ]; then
  echo "==> Creating config.json from config.example.json..."
  cp config.example.json config.json
fi

chmod +x pi/kiosk.sh

echo "==> Installing systemd service for user '$RUN_USER' (requires sudo)..."
sed -e "s|__USER__|$RUN_USER|g" -e "s|__APP_DIR__|$APP_DIR|g" pi/rasp-display.service \
  | sudo tee /etc/systemd/system/rasp-display.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now rasp-display.service

echo "==> Installing X11 kiosk autostart..."
mkdir -p "$HOME/.config/autostart"
sed -e "s|__APP_DIR__|$APP_DIR|g" pi/rasp-display-kiosk.desktop \
  > "$HOME/.config/autostart/rasp-display-kiosk.desktop"

echo ""
echo "Done! Backend is running on http://$(hostname -I | awk '{print $1}'):8000"
echo "Note: Your existing rclone cron job was left untouched."
echo "Tip: Check ~/.config/autostart/ or ~/.config/lxsession/ to disable any old 'feh' autostart,"
echo "     then reboot (or run ./pi/kiosk.sh &) to launch the touchscreen UI."
