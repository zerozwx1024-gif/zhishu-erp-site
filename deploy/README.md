# Single-server deployment

This deployment keeps MySQL in Docker and runs the application from a Python
virtual environment managed by systemd.

## Production endpoints

- GitHub Pages: `https://zerozwx1024-gif.github.io/zhishu-erp-site/`
- API: `https://101.200.165.68.sslip.io/api/`
- Private source: `https://github.com/zerozwx1024-gif/zhishu-erp-cloud`
- Public frontend: `https://github.com/zerozwx1024-gif/zhishu-erp-site`

## Paths

- Application: `/opt/zhishu-erp`
- Backend environment: `/opt/zhishu-erp/backend/.env`
- Frontend static files: `/var/www/zhishu-erp`
- Database backups: `/opt/backups/zhishu-erp`

## Services

- `zhishu-backend.service`
- `zhishu-online.service`
- `zhishu-worker.service`
- `zhishu-ai-worker.service`
- `zhishu-audit-relay.service`
- `nginx.service`

Backend ports listen on loopback only. Nginx is the only public HTTP entry.

## HTTPS

The production hostname uses the DNS-only `sslip.io` name mapped to the
server's public IPv4 address. Certbot manages the certificate and renewal:

```bash
certbot --nginx \
  -d 101.200.165.68.sslip.io \
  --agree-tos \
  --register-unsafely-without-email \
  --redirect
```

## Update

```bash
cd /opt/zhishu-erp/backend
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput
systemctl restart zhishu-backend zhishu-online
systemctl restart zhishu-worker zhishu-ai-worker zhishu-audit-relay
```

Build frontend artifacts outside the 2 GB server, then replace
`/var/www/zhishu-erp` and reload Nginx.

For GitHub Pages, build with:

```powershell
$env:VITE_BASE_PATH = "/zhishu-erp-site/"
$env:VITE_API_BASE_URL = "https://101.200.165.68.sslip.io/api"
npm.cmd run build
Copy-Item dist/index.html dist/404.html -Force
```

## Backup

`/usr/local/sbin/zhishu-erp-backup` creates a compressed `mysqldump`.
`/etc/cron.d/zhishu-erp-backup` runs it daily at 02:30 and keeps 14 days.

