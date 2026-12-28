# Single-server deployment

This deployment keeps MySQL in Docker and runs the application from a Python
virtual environment managed by systemd.

## Production endpoints

- GitHub Pages: `https://zerozwx1024-gif.github.io/zhishu-erp-site/`
- API: `https://101.200.165.68/api/`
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

The primary API endpoint uses the server's public IPv4 address directly:
`https://101.200.165.68/api/`. Let's Encrypt issues a short-lived certificate
whose critical subjectAltName is `IP Address:101.200.165.68`; browsers
therefore validate the IP connection without a certificate warning.

`acme.sh` is installed at `/root/.acme.sh/acme.sh`. It uses the Let's Encrypt
`shortlived` profile, an EC-384 account/domain key, HTTP-01 webroot validation
under `/var/www/zhishu-erp-acme`, and a renewal window three days before
expiry. Let's Encrypt's renewal-info window may ask for renewal earlier.

`zhishu-ip-cert-renew.timer` invokes `acme.sh --cron` at 00:20, 06:20, 12:20
and 18:20 with a randomized delay. After a successful renewal, acme.sh calls
`/usr/local/sbin/zhishu-ip-cert-deploy`. The deploy script:

1. validates the leaf certificate, private key match, IP SAN, full chain and
   trust against the system CA bundle;
2. refuses to deploy a certificate with less than 48 hours remaining;
3. copies validated material into an immutable version directory;
4. atomically switches `/etc/zhishu-erp/tls/ip/current`;
5. runs `nginx -t`, reloads Nginx and confirms the served certificate
   fingerprint;
6. restores the previous certificate link if validation, reload or served
   certificate verification fails.

Manual checks are available through:

```bash
systemctl start zhishu-ip-cert-renew.service
systemctl start zhishu-ip-cert-check.service
journalctl -u zhishu-ip-cert-renew.service
journalctl -u zhishu-ip-cert-check.service
tail -n 20 /var/log/zhishu-ip-cert-check.jsonl
```

The daily check records expiry state and fails its systemd unit when fewer
than 48 hours remain, when the certificate is missing/invalid, or when Nginx
serves a different fingerprint. Alerts are appended to
`/var/log/zhishu-ip-cert-alerts.jsonl`, logged at error priority and sent to
`ZHISHU_ALERT_WEBHOOK_URL` when that variable is present in
`/opt/zhishu-erp/backend/.env` or the service environment.

The legacy `101.200.165.68.sslip.io` virtual host and its existing Certbot
certificate remain as a migration fallback. New frontend builds use the IP
endpoint only.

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
- `zhishu-ip-cert-renew.timer` checks short-lived IP certificate renewal four
  times daily and uses the validated, rollback-capable deployment script.
- `zhishu-ip-cert-check.timer` checks certificate expiry and the certificate
  actually served by Nginx every day; a remote webhook is sent when configured.
- `zhishu-restore-check.timer` restores the latest backup into a temporary
  isolated MySQL container every Sunday at 03:30 and verifies it has the
  expected tables.
- A real multi-host deployment requires a second host plus shared database and
  Redis infrastructure.

