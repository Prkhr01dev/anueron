#!/bin/sh
# Saves the database and recordings to ~/anueron-backups and keeps 7 days. The files hold
# names and voices: treat them like the server itself. Schedule: docs/DEPLOYMENT.md, step 9.
set -eu
cd "$(dirname "$0")/.."
umask 077
folder=${BACKUP_DIR:-$HOME/anueron-backups}
name=$(date -u +%Y%m%dT%H%M%SZ)
partial=$folder/.$name.partial
compose() { docker compose --file deploy/compose.yaml --env-file .env "$@"; }

mkdir -p "$partial"
trap 'rm -rf "$partial"' EXIT
compose exec -T db pg_dump --username=postgres --format=custom anueron > "$partial/database.dump"
# Second, so every recording that the saved rows name is there.
compose exec -T api tar --create --directory=/data . > "$partial/recordings.tar"
# Only a complete backup gets its final name.
mv "$partial" "$folder/$name"
find "$folder" -mindepth 1 -maxdepth 1 -type d -mtime +6 -exec rm -rf {} +
echo "Saved $folder/$name"
