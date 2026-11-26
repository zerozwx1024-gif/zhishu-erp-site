# Single-server deployment

This deployment keeps MySQL in Docker and runs the application from a Python
virtual environment managed by systemd.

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

## Backup

`/usr/local/sbin/zhishu-erp-backup` creates a compressed `mysqldump`.
`/etc/cron.d/zhishu-erp-backup` runs it daily at 02:30 and keeps 14 days.

