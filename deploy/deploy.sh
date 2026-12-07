#!/usr/bin/env bash
set -euo pipefail
DOMAIN="${1:-}"
APP_DIR=/opt/seedops
if [ -z "$DOMAIN" ]; then echo "usage: sudo ./deploy.sh seedops.example.com"; exit 1; fi
if [ "$(id -u)" != "0" ]; then echo "run as root"; exit 1; fi

apt-get update
apt-get install -y python3 python3-venv python3-pip nginx certbot python3-certbot-nginx ufw

id -u seedops >/dev/null 2>&1 || useradd --system --create-home --home-dir "$APP_DIR" --shell /usr/sbin/nologin seedops
mkdir -p "$APP_DIR"
if command -v rsync >/dev/null 2>&1; then
  rsync -a --exclude .venv --exclude instance --exclude .git ./ "$APP_DIR"/
else
  cp -a . "$APP_DIR"/
fi

cd "$APP_DIR"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install -U pip --quiet
.venv/bin/python -m pip install -r requirements.txt --quiet

mkdir -p "$APP_DIR/instance" "$APP_DIR/agent"
[ -f .env ] || cp .env.example .env
SECRET="$(python3 -c 'import secrets;print(secrets.token_hex(32))')"
sed -i "s|^SEEDOPS_SECRET=.*|SEEDOPS_SECRET=$SECRET|" .env
sed -i "s|^SEEDOPS_DB=.*|SEEDOPS_DB=$APP_DIR/instance/seedops.db|" .env
sed -i "s|^SEEDOPS_SECURE=.*|SEEDOPS_SECURE=1|" .env
sed -i "s|^SEEDOPS_TRUST_PROXY=.*|SEEDOPS_TRUST_PROXY=1|" .env
sed -i "s|^SEEDOPS_PUBLIC=.*|SEEDOPS_PUBLIC=https://$DOMAIN|" .env
chmod 600 .env

cp deploy/seedops.service /etc/systemd/system/seedops.service
sed "s|__DOMAIN__|$DOMAIN|g" deploy/nginx.conf > /etc/nginx/sites-available/seedops
ln -sf /etc/nginx/sites-available/seedops /etc/nginx/sites-enabled/seedops
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl restart nginx

chown -R seedops:seedops "$APP_DIR"
systemctl daemon-reload
systemctl enable --now seedops
sleep 2

ufw allow OpenSSH || true
ufw allow 'Nginx Full' || true
yes | ufw enable || true

certbot --nginx -d "$DOMAIN" --agree-tos -m "admin@$DOMAIN" --redirect -n || true
systemctl restart seedops

echo
echo "Deployed. Open https://$DOMAIN and sign in as manager / ChangeMe!2026"
echo "Logs: journalctl -u seedops -f"
