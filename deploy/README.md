# Single-server deployment

This deployment keeps MySQL in Docker and runs the application from a Python
virtual environment managed by systemd.

## Production endpoints

- GitHub Pages: `https://zerozwx1024-gif.github.io/zhishu-erp-site/`
- API: `https://101.200.165.68.sslip.io/api/`
- Source and published frontend: `https://github.com/zerozwx1024-gif/zhishu-erp-site`

## Paths

- Application: `/opt/zhishu-erp`
- Backend environment: `/opt/zhishu-erp/backend/.env`
- Frontend static files: `/var/www/zhishu-erp`
- Database backups: `/opt/backups/zhishu-erp`
- Deployment and historical artifact backups: `/opt/backups/zhishu-erp/deploy`

The application directory `/opt/zhishu-erp` is a runtime directory, not a Git
checkout. Deployment history and legacy Git metadata are kept outside the
application tree.

## Services

- `zhishu-backend.service`
- `zhishu-online.service`
- `zhishu-worker.service`
- `zhishu-ai-worker.service`
- `zhishu-audit-relay.service`
- `nginx.service`

Backend ports listen on loopback only. Nginx is the only public HTTP entry.

## AI dispatch compatibility modes

MySQL remains the source of truth for AI listing task state. Redis is an
optional low-latency dispatch layer and API-key lease coordinator.

- `AI_LISTING_REDIS_ENABLED=False` uses the original MySQL key workers.
- `AI_LISTING_REDIS_ENABLED=True` reads task IDs from Redis Streams, then
  atomically claims each task in MySQL before processing it.
- `AI_LISTING_REDIS_REQUIRED=False` falls back to MySQL if Redis is
  temporarily unavailable.
- `AI_LISTING_REDIS_REQUIRED=True` prevents running without a Redis key
  lease. Use this mode when more than one worker host is active.

Current production uses `AI_LISTING_REDIS_ENABLED=True` with
`AI_LISTING_REDIS_REQUIRED=False`. The worker has been verified in
`redis-optional` mode with a live Stream Group and a disposable task message.

`redis` is enabled automatically when `AI_LISTING_REDIS_REQUIRED=True`.
Run `services/amazon/amazon_ai_worker.py` in Redis modes; embedded MySQL
workers are intentionally disabled so they cannot bypass the key lease.
Pending MySQL tasks are periodically re-published, so a Redis restart cannot
permanently strand a task.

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

Use the repeatable deployment script from the repository root:

```powershell
.\deploy\Deploy-Server.ps1
```

The script:

- requires a clean Git working tree;
- builds production source from the committed `HEAD`;
- refuses deployment while AI tasks are pending or running;
- stores the previous backend and frontend files under
  `/opt/backups/zhishu-erp/deploy/releases`;
- installs dependencies, runs migrations, restarts services and verifies the
  health endpoint;
- runs a verified database backup after deployment.

Use `-SkipFrontend` for a backend-only release. A backend-only deployment does
not modify `/var/www/zhishu-erp`.

Manual release remains available for recovery:

```bash
cd /opt/zhishu-erp/backend
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput
systemctl restart zhishu-backend zhishu-online
systemctl restart zhishu-worker zhishu-ai-worker zhishu-audit-relay
```

Build frontend artifacts outside the 2 GB server, then replace
`/var/www/zhishu-erp` and reload Nginx.

For GitHub Pages, build and publish from the repository root:

```powershell
.\deploy\publish-pages.ps1 -Message "deploy: update frontend"
```

## Backup

`/usr/local/sbin/zhishu-erp-backup` creates a compressed `mysqldump`.
`/etc/cron.d/zhishu-erp-backup` runs it daily at 02:30 and keeps 14 days.
The backup is written to a temporary file, gzip-tested, size-checked and only
then promoted to the final `.sql.gz` file.
Backups use the application database account and do not depend on the stored
container root password.

## Single-server guardrails

The application is still a single-server deployment. The following operational
guards reduce failure risk but do not provide high availability:

- `zhishu-health-check.timer` runs every 15 minutes.
- Health state is appended to `/var/log/zhishu-erp-health.jsonl`.
- The health JSONL file is rotated weekly with eight compressed generations.
- The check covers services, HTTP health, MySQL, Redis, disk, memory and backup
  freshness.
- `zhishu-restore-check.timer` restores the latest backup into a temporary
  isolated MySQL container every Sunday at 03:30 and verifies it has the
  expected tables.
- A real multi-host deployment requires a second host plus shared database and
  Redis infrastructure.

