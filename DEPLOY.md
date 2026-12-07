# Deploy SeedOps on a server with a domain

Shape: Debian/Ubuntu, nginx in front, gunicorn behind, systemd unit, Let's Encrypt TLS.

## 1. DNS
Create an A record: `seedops.yourdomain.com` -> server IPv4. Wait until it resolves.

## 2. Upload
```bash
scp -r SeedOps root@YOUR_SERVER_IP:/root/
ssh root@YOUR_SERVER_IP
cd /root/SeedOps
```

## 3. Deploy
```bash
chmod +x deploy/deploy.sh
./deploy/deploy.sh seedops.yourdomain.com
```
The script creates the service user, venv, systemd unit, nginx vhost, firewall rules and
obtains the certificate. Safe to re-run.

## 4. First sign-in
Open `https://seedops.yourdomain.com` -> `manager` / `ChangeMe!2026` -> set a new password.

## 5. Workers
Each worker runs `Start Agent.bat` with `agent/server.txt` containing
`https://seedops.yourdomain.com`. Create the worker first.

## Operations
- Logs: `journalctl -u seedops -f`
- Restart: `systemctl restart seedops`
- Update: upload new code over /opt/seedops, then `systemctl restart seedops`
- Backups: app Backup page, plus a daily cron copy of `instance/seedops.db` off-box.

## Notes
- `.env` holds SEEDOPS_SECRET, SEEDOPS_DB, SEEDOPS_SECURE=1, SEEDOPS_TRUST_PROXY=1.
- Behind nginx the app trusts one proxy hop so real client IPs reach throttle + access log.
