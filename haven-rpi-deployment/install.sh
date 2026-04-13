#!/bin/bash
# Haven PPE Monitor — Raspberry Pi installer
# Run as your normal user (not root). Uses sudo where needed.
set -e

INSTALL_DIR="/opt/haven-monitor"
CONFIG_DIR="/opt/haven-monitor/config"
LOG_DIR="/var/log/haven-monitor"
SERVICE_USER="${SUDO_USER:-${USER}}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=================================================="
echo " Haven PPE Monitor Installer"
echo " Install dir : $INSTALL_DIR"
echo " Service user: $SERVICE_USER"
echo "=================================================="

# 1. System dependencies
echo ""
echo "[1/6] Installing system dependencies..."
sudo apt-get update -qq
sudo apt-get install -y python3-pip python3-venv python3-picamera2 \
    libopenjp2-7 libtiff6

# 2. Create install directory
echo ""
echo "[2/6] Creating install directory..."
sudo mkdir -p "$INSTALL_DIR"
sudo chown "$SERVICE_USER:$SERVICE_USER" "$INSTALL_DIR"

# 3. Create venv with system-site-packages so picamera2 is accessible
echo ""
echo "[3/6] Creating Python venv (with system-site-packages for picamera2)..."
python3 -m venv --system-site-packages "$INSTALL_DIR/venv"
source "$INSTALL_DIR/venv/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet -r "$SCRIPT_DIR/requirements_rpi.txt"

# 4. Copy application files
echo ""
echo "[4/6] Copying application files..."
cp -r "$SCRIPT_DIR/inference/" "$INSTALL_DIR/"
cp -r "$SCRIPT_DIR/models/"    "$INSTALL_DIR/"

# Config: copy default if no existing config
mkdir -p "$CONFIG_DIR"
if [ ! -f "$CONFIG_DIR/config.yaml" ]; then
    cp "$SCRIPT_DIR/config/default.yaml" "$CONFIG_DIR/config.yaml"
    echo "  Default config written to $CONFIG_DIR/config.yaml"
    echo "  Edit it before starting the service."
else
    echo "  Existing config found at $CONFIG_DIR/config.yaml — not overwritten."
fi

# 5. Create log directory
echo ""
echo "[5/6] Creating log directory..."
sudo mkdir -p "$LOG_DIR"
sudo chown "$SERVICE_USER:$SERVICE_USER" "$LOG_DIR"

# 6. Sudoers entry for service control via API
echo ""
echo "[6/7] Configuring sudoers for service control..."
SUDOERS_FILE="/etc/sudoers.d/haven-monitor"
echo "$SERVICE_USER ALL=(ALL) NOPASSWD: /bin/systemctl start haven-monitor, /bin/systemctl stop haven-monitor, /bin/systemctl restart haven-monitor" | sudo tee "$SUDOERS_FILE" > /dev/null
sudo chmod 440 "$SUDOERS_FILE"
echo "  Sudoers entry written to $SUDOERS_FILE"

# 7. Install systemd service
echo ""
echo "[7/7] Installing systemd service..."
SERVICE_FILE="$SCRIPT_DIR/systemd/haven-monitor.service"
TMP_SERVICE="/tmp/haven-monitor.service"
sed "s/HAVEN_USER/$SERVICE_USER/g" "$SERVICE_FILE" > "$TMP_SERVICE"
sudo cp "$TMP_SERVICE" /etc/systemd/system/haven-monitor.service
sudo systemctl daemon-reload
sudo systemctl enable haven-monitor
rm "$TMP_SERVICE"

echo ""
echo "=================================================="
echo " Installation complete!"
echo ""
echo " Next steps:"
echo "   1. Edit config:   nano $CONFIG_DIR/config.yaml"
echo "      - Set webhook_url if you want alerts"
echo "      - Adjust required_ppe_classes as needed"
echo ""
echo "   2. Start service: sudo systemctl start haven-monitor"
echo "   3. Check status:  sudo systemctl status haven-monitor"
echo "   4. View logs:     journalctl -u haven-monitor -f"
echo "   5. Violations:    tail -f $LOG_DIR/violations.jsonl"
echo "   6. API health:    curl http://localhost:8765/health"
echo "=================================================="
