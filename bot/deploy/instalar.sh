#!/usr/bin/env bash
# Instala o bot numa VM Linux limpa (Ubuntu/Debian). Rode como root:
#   curl -fsSL https://raw.githubusercontent.com/SEU-USUARIO/pracinha-bot/main/deploy/instalar.sh | bash -s pracinha.online
set -euo pipefail

DOMINIO="${1:-pracinha.online}"
DESTINO=/home/pracinha/Variant-hub
APP="$DESTINO/bot"

apt-get update
apt-get install -y python3 python3-venv python3-pip git caddy ufw

# O bot usa ~80 MB; a swap de 1 GB e so rede de seguranca.
if ! swapon --show | grep -q swapfile; then
  fallocate -l 1G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

id -u pracinha >/dev/null 2>&1 || useradd -m -s /bin/bash pracinha

if [ ! -d "$DESTINO/.git" ]; then
  sudo -u pracinha git clone "${REPO:-https://github.com/johnadriansilva04-byte/Variant-hub.git}" "$DESTINO"
fi

sudo -u pracinha python3 -m venv "$APP/.venv"
sudo -u pracinha "$APP/.venv/bin/pip" install -r "$APP/requirements.txt"
mkdir -p "$APP/dados"
chown -R pracinha:pracinha "$DESTINO"

sed "s/pracinha\.online/$DOMINIO/" "$APP/deploy/Caddyfile" > /etc/caddy/Caddyfile
sed "s#/home/pracinha/pracinha-bot#/home/pracinha/Variant-hub/bot#g" "$APP/deploy/pracinha-bot.service" > /etc/systemd/system/pracinha-bot.service

ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

systemctl daemon-reload
systemctl enable --now pracinha-bot
systemctl enable --now caddy
systemctl --no-pager status pracinha-bot --lines=5 || true
