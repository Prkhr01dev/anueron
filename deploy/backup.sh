#!/bin/sh
# Saves the database and recordings to ~/anueron-backups and keeps 7 days. The files hold
# names and voices: treat them like the server itself. Schedule: docs/DEPLOYMENT.md, section 3.
set -eu
cd "$(dirname "$0")/.."
umask 077
folder=${BACKUP_DIR:-$HOME/anueron-backups}
name=$(date -u +%Y%m%dT%H%M%SZ)
partial=$folder/.$name.partial
compose() { docker compose --file deploy/compose.yaml --env-file .env "$@"; }
is_running() { [ -n "$(compose ps --quiet --status running "$1")" ]; }

mkdir -p "$partial"
trap 'rm -rf "$partial"' EXIT
is_running db || compose up --detach --wait db
compose exec -T db pg_dump --username=postgres --format=custom anueron > "$partial/database.dump"
# Second, so every recording that the saved rows name is there. Unfinished ones are fetched again.
save_recordings="tar --create --exclude=*.part --directory=/data ."
if is_running api; then
  compose exec -T api $save_recordings > "$partial/recordings.tar"
else
  # Without a log driver, or the recordings would also be written to the server's log.
  LOG_DRIVER=none compose run --rm --no-deps -T api $save_recordings > "$partial/recordings.tar"
fi
# Only a complete backup gets its final name.
mv "$partial" "$folder/$name"
find "$folder" -mindepth 1 -maxdepth 1 -type d -mtime +6 -exec rm -rf {} +
echo "Saved $folder/$name"
