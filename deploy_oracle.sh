#!/usr/bin/env bash
set -euo pipefail

# One-step setup for Oracle Cloud Always Free (Ubuntu 22.04 / 24.04 ARM or AMD)
# Persists all accounts, SQLite leads, queues & PDFs in ./data on Oracle's disk.

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"

TOTAL_MEM_MB="$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 2048)"
if [ "$TOTAL_MEM_MB" -lt 1500 ] && [ ! -f /swapfile ] && [ "$(swapon --show | wc -l)" -eq 0 ]; then
  echo "==> [0/4] Adding 1GB swap for smooth Docker build on 1GB RAM VM..."
  sudo fallocate -l 1G /swapfile 2>/dev/null || sudo dd if=/dev/zero of=/swapfile bs=1M count=1024
  sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null || true
fi

echo "==> [1/4] Installing Docker & Compose (if needed)..."
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER" || true
fi

if ! docker compose version >/dev/null 2>&1; then
  sudo apt-get update -y && sudo apt-get install -y docker-compose-plugin
fi

echo "==> [2/4] Opening Linux firewall ports (80, 443, 7860)..."
if command -v iptables >/dev/null 2>&1; then
  for port in 80 443 7860; do
    if ! sudo iptables -C INPUT -p tcp --dport "$port" -j ACCEPT 2>/dev/null; then
      sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport "$port" -j ACCEPT || true
    fi
  done
  if command -v netfilter-persistent >/dev/null 2>&1; then
    sudo netfilter-persistent save || true
  fi
fi
if command -v ufw >/dev/null 2>&1 && sudo ufw status | grep -q "Status: active"; then
  sudo ufw allow 80/tcp || true
  sudo ufw allow 443/tcp || true
  sudo ufw allow 7860/tcp || true
fi

echo "==> [3/4] Creating persistent ./data & .env secret..."
mkdir -p "$APP_DIR/data"
if [ ! -f "$APP_DIR/.env" ]; then
  SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))' 2>/dev/null || openssl rand -hex 32)"
  cat > "$APP_DIR/.env" <<EOF
ZUGZWANG_MULTIUSER=1
ZUGZWANG_SECRET=$SECRET
ZUGZWANG_BIND_PORT=7860
EOF
  chmod 600 "$APP_DIR/.env"
fi

echo "==> [4/4] Building & starting ZUGZWANG Web (with auto-restart)..."
sudo docker compose up -d --build

PUBLIC_IP="$(curl -fsSL https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')"
echo ""
echo "=========================================================="
echo " ZUGZWANG Web is LIVE permanently!"
echo " URL: http://${PUBLIC_IP}:7860"
echo " Data stored permanently in: ${APP_DIR}/data"
echo "=========================================================="
