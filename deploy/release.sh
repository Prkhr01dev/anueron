#!/bin/sh
# Puts one commit live, after a backup:  deploy/release.sh origin/main
# Also rolls back:                       deploy/release.sh <earlier commit>
set -eu
cd "$(dirname "$0")/.."
commit=$(git rev-parse --verify --short=12 "${1:?name a commit}^{commit}")
[ -z "$(git status --porcelain --untracked-files=no)" ] || {
  echo "Stopped: files on this server were edited. Undo that first (git status)."; exit 1; }
compose() { docker compose --file deploy/compose.yaml --env-file .env "$@"; }

# Saved while .env still names the running release. This looks for data, not for a running site:
# the migration below also changes the data of a site that is down.
if docker volume inspect anueron-live_db > /dev/null 2>&1; then deploy/backup.sh; fi
git checkout --quiet --detach "$commit"
# Built before .env changes, so a failed build leaves the running release as it was.
RELEASE=$commit compose build
sed -i "s/^RELEASE=.*/RELEASE=$commit/" .env
compose up --detach
echo "Live: $commit"
