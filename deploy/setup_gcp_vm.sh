#!/bin/bash
# One-command setup for FlowPulse on a Google Cloud Always Free Ubuntu e2-micro VM.
# Run INSIDE your uploaded /opt/flowpulse directory as your normal VM user:
#   chmod +x deploy/setup_gcp_vm.sh && ./deploy/setup_gcp_vm.sh
set -e

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_USER="$(whoami)"
DOMAIN="${1:-}"

echo "=================================================="
echo "  Setting up FlowPulse in ${APP_DIR}"
echo "=================================================="

sudo apt-get update -y
sudo apt-get install -y python3 debian-keyring debian-archive-keyring apt-transport-https curl ca-certificates

# Install Caddy (optional free automatic HTTPS if you point a domain)
if ! command -v caddy >/dev/null 2>&1; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y caddy
fi

if [ ! -f "${APP_DIR}/.env" ]; then
  cp "${APP_DIR}/.env.example" "${APP_DIR}/.env"
  echo ""
  echo "WARNING: Created ${APP_DIR}/.env from template."
  echo "Edit it with:  nano ${APP_DIR}/.env"
  echo "Set ALPACA_API_KEY, ALPACA_SECRET_KEY, and FLOWPULSE_PASSWORD before sharing!"
  echo ""
fi

# Ensure systemd service runs FlowPulse 24/7 & auto-restarts on boot/crash
sudo tee /etc/systemd/system/flowpulse.service >/dev/null <<EOF
[Unit]
Description=FlowPulse Market Flow & Regime Server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${APP_USER}
WorkingDirectory=${APP_DIR}
Environment=HOST=127.0.0.1
Environment=PORT=8090
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/python3 ${APP_DIR}/server.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable flowpulse
sudo systemctl restart flowpulse

# Configure Caddy reverse proxy
if [ -n "$DOMAIN" ]; then
  sudo tee /etc/caddy/Caddyfile >/dev/null <<EOF
${DOMAIN} {
    reverse_proxy 127.0.0.1:8090
}
EOF
  echo "Configured automatic HTTPS for https://${DOMAIN}"
else
  sudo tee /etc/caddy/Caddyfile >/dev/null <<EOF
:80 {
    reverse_proxy 127.0.0.1:8090
}
EOF
  echo "Configured HTTP on port 80 (pass your domain as arg 1 later for automatic HTTPS)."
fi

sudo systemctl enable caddy
sudo systemctl restart caddy

sleep 2
echo ""
sudo systemctl --no-pager --full status flowpulse | head -n 12
echo ""
echo "Done! Test health check:"
curl -s http://127.0.0.1:8090/health && echo ""
echo "Edit secrets anytime:   nano ${APP_DIR}/.env && sudo systemctl restart flowpulse"
echo "View live logs:         sudo journalctl -u flowpulse -f"
