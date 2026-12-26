#!/bin/sh
# Replaces ALL current data with one backup:  deploy/restore.sh ~/anueron-backups/<name>
set -eu
[ -s "${1:?name the backup folder}/database.dump" ] && [ -s "$1/recordings.tar" ] || {
  echo "Not a complete backup: $1"; exit 1; }
backup=$(cd "$1" && pwd)
cd "$(dirname "$0")/.."
compose() { docker compose --file deploy/compose.yaml --env-file .env "$@"; }

printf 'This deletes everything saved since that backup. Type RESTORE to go on: '
read -r answer
[ "$answer" = RESTORE ] || { echo "Nothing changed."; exit 1; }

compose stop proxy api worker
compose exec -T db pg_restore --username=postgres --dbname=postgres --clean --if-exists --create \
  --exit-on-error < "$backup/database.dump"
# Whatever waited then may have been done since. Nobody may be called or messaged twice.
compose exec -T db psql --username=postgres --dbname=anueron --set=ON_ERROR_STOP=1 --command="
  UPDATE jobs SET status = 'failed', error = 'restored', leased_until = NULL
  WHERE kind IN ('place_call', 'send_whatsapp') AND status IN ('queued', 'running')"
compose run --rm --no-deps -T api sh -c \
  'find /data -mindepth 1 -delete && tar --extract --directory=/data' < "$backup/recordings.tar"
compose up --detach
echo "Restored $backup"
