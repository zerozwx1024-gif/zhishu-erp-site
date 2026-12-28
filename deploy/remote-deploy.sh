#!/bin/bash
set -euo pipefail

backend_archive=$1
frontend_archive=$2
stamp=$3
commit=$4

runtime=/opt/zhishu-erp
release_root=/opt/backups/zhishu-erp/deploy/releases
release_dir="$release_root/$stamp-$commit"
stage_dir="$(mktemp -d "/tmp/zhishu-stage-$stamp.XXXXXX")"
frontend_stage="$(mktemp -d "/tmp/zhishu-frontend-$stamp.XXXXXX")"

cleanup() {
  rm -rf -- "$stage_dir" "$frontend_stage"
}
trap cleanup EXIT

test -f "$backend_archive"
tar -tf "$backend_archive" >/dev/null
if [ "$frontend_archive" != "-" ]; then
  test -f "$frontend_archive"
  tar -tzf "$frontend_archive" >/dev/null
fi

set -a
source "$runtime/backend/.env"
set +a
MYSQL_CONTAINER="${MYSQL_CONTAINER:-mysql}"

active_tasks="$(
  docker exec -e MYSQL_PWD="$DB_PASSWORD" "$MYSQL_CONTAINER" \
    mysql -N -B -u"$DB_USER" "$DB_NAME" \
    -e "SELECT COUNT(*) FROM erp_amazon_listing_generation WHERE status IN ('pending', 'running');"
)"
if [ "${active_tasks:-0}" -ne 0 ]; then
  echo "Refusing deployment: $active_tasks pending/running AI task(s)." >&2
  exit 1
fi

mkdir -p "$release_dir"
chmod 700 "$release_root" "$release_dir"

tar -czf "$release_dir/backend-before.tar.gz" \
  -C "$runtime" \
  --exclude='backend/.env' \
  --exclude='backend/.env.before-*' \
  --exclude='backend/.env.tmp' \
  --exclude='backend/.t*' \
  --exclude='backend/.venv' \
  --exclude='backend/__pycache__' \
  --exclude='backend/**/__pycache__' \
  --exclude='backend/services/amazon/*.lock' \
  backend deploy

if [ -d /var/www/zhishu-erp ]; then
  tar -czf "$release_dir/frontend-before.tar.gz" \
    -C /var/www zhishu-erp
fi

tar -xf "$backend_archive" -C "$stage_dir"
cp -a "$stage_dir/backend/." "$runtime/backend/"
cp -a "$stage_dir/deploy/." "$runtime/deploy/"

if [ "$frontend_archive" != "-" ]; then
  tar -xzf "$frontend_archive" -C "$frontend_stage"
  mkdir -p /var/www/zhishu-erp
  # Keep previous hashed chunks so already-open tabs can finish navigating
  # while the new index.html rolls out.
  rsync -a "$frontend_stage/" /var/www/zhishu-erp/
  chown -R www-data:www-data /var/www/zhishu-erp
fi

cd "$runtime/backend"
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput

systemctl restart \
  zhishu-backend \
  zhishu-online \
  zhishu-worker \
  zhishu-ai-worker \
  zhishu-audit-relay

for _ in $(seq 1 30); do
  if curl -fs --max-time 3 http://127.0.0.1:8000/api/health/ >/dev/null; then
    break
  fi
  sleep 2
done
curl -fsS --max-time 5 http://127.0.0.1:8000/api/health/

bash "$runtime/deploy/ops/install-ops"
/usr/local/sbin/zhishu-erp-backup
/usr/local/sbin/zhishu-erp-health-check >/dev/null

echo "Deployment completed: $release_dir"
echo "Rollback source backup: $release_dir/backend-before.tar.gz"
