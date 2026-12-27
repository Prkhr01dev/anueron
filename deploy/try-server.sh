#!/bin/bash
# Runs the live server's own scripts on a throwaway machine and checks the result. The check
# workflow uses it. It has the live project's name and deletes its data, so it runs only there.
set -Eeuo pipefail
[ "${CI:-}" = true ] || { echo "Only for the check workflow: this deletes the site's data."; exit 1; }
cd "$(dirname "$0")/.."
export BACKUP_DIR=$PWD/../try-backups
# On some of GitHub's machines their own proxy has 127.0.0.2:443, so 443 on every address is taken.
export PUBLISH_ON=127.0.0.1:
site=https://localhost
api=$site/api/v1
compose() { docker compose --file deploy/compose.yaml --env-file .env "$@"; }
failed=
trap 'failed="line $LINENO: $BASH_COMMAND"' ERR # As written here, so without any value.
finish() {
  compose ps --all; compose logs --tail 40
  [ -z "$failed" ] || { echo "Ports 80 and 443 are held by:"
    sudo ss -Hltnp '( sport = :80 or sport = :443 )' | awk '{print $4, $NF}'; }
  compose down --volumes
  [ -z "$failed" ] || echo "FAILED at $failed"
}
trap finish EXIT

say() { echo; echo "== $*"; }
expect() { # what, wanted, found
  [ "$2" = "$3" ] || { echo "FAILED: $1: wanted $2, found $3"; exit 1; }
  echo "ok: $1"
}
status() { curl -sk --max-time 60 -o /dev/null -w '%{http_code}' -H "Origin: $site" "$@"; }
backups() { find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '2*' | wc -l; }
businesses() { compose exec -T api python -m app.cli businesses | wc -l; }
open_business() { # name, cookie file
  local token body
  token=$(compose exec -T api python -m app.cli invite-owner --email "$1@example.com" --business "$1" \
    | sed -n 's/.*#token=//p')
  body="{\"token\": \"$token\", \"password\": \"$(openssl rand -hex 16)\"}"
  expect "owner of $1 signs up" 204 \
    "$(status -c "$2" -H 'Content-Type: application/json' -d "$body" $api/sign-up)"
}

say "First release"
deploy/create-env.sh localhost
expect ".env is private" 600 "$(stat -c %a .env)"
! deploy/create-env.sh localhost || { echo "FAILED: .env was replaced"; exit 1; }
# Not real, so that the worker starts. Nothing in a container can reach the internet below.
for name in SARVAM_API_KEY SARVAM_AGENTS_API_KEY SARVAM_ORG_ID SARVAM_WORKSPACE_ID SARVAM_AGENT_ID; do
  sed -i "s|^$name=.*|$name=not-real|" .env; done
RELEASE=$(git rev-parse --short=12 HEAD) compose build --quiet
sudo iptables --insert DOCKER-USER --out-interface "$(ip route show default | awk '{print $5; exit}')" \
  --match conntrack --ctstate NEW --jump DROP
deploy/release.sh HEAD
expect "nothing to back up yet" 0 "$(backups 2> /dev/null)"

say "The site"
expect "health" 200 "$(curl -sk --retry 20 --retry-delay 2 --retry-all-errors -o /dev/null -w '%{http_code}' $api/health)"
expect "screens" 200 "$(status $site/)"
expect "HTTP moves to HTTPS" 308 "$(status http://localhost/)"
expect "no API docs" 404 "$(status $site/openapi.json)"
expect "no open database" "" "$(docker port "$(compose ps --quiet db)")"
expect "calls from another site are refused" 403 "$(curl -sk --http1.1 --max-time 10 -o /dev/null \
  -w '%{http_code}' -H 'Origin: https://example.com' -H 'Connection: Upgrade' -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: AAAAAAAAAAAAAAAAAAAAAA==' $api/browser-calls/ws)"
compose logs worker | grep -q worker.started
expect "worker runs" running "$(compose ps --format '{{.State}}' worker)"

say "Accounts and files"
open_business one one.cookies
files="$api/files/read?kind=products"
compose exec -T api python -c "
import sys, openpyxl
book = openpyxl.Workbook()
book.active.append(['name', 'unit', 'available'])
book.active.append(['Test soap', 'piece', 5])
book.save(sys.stdout.buffer)" > stock.xlsx
curl -skf --max-time 60 -b one.cookies -H "Origin: $site" --data-binary @stock.xlsx "$files" | grep -q 'Test soap'
echo "ok: an Excel file is read"
head -c 2000001 /dev/zero > large
expect "a file over 2 MB is refused" 413 "$(status -b one.cookies --data-binary @large "$files")"

say "Backup and restore"
compose exec -T api sh -c 'mkdir -p /data/recordings && echo sound > /data/recordings/test.wav'
deploy/backup.sh
saved=$(find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '2*')
open_business two two.cookies
expect "two businesses" 2 "$(businesses)"
expect "each sees only its own people" 1 \
  "$(curl -skf -b two.cookies $api/users | python3 -c 'import json, sys; print(json.load(sys.stdin)["total"])')"
compose exec -T api rm /data/recordings/test.wav
echo RESTORE | deploy/restore.sh "$saved"
expect "the second business is gone" 1 "$(businesses)"
expect "the recording is back" sound "$(compose exec -T api cat /data/recordings/test.wav)"
expect "the first owner is still signed in" 200 "$(status -b one.cookies $api/session)"

say "A release while the site is down"
compose stop api worker db
sleep 1
deploy/release.sh HEAD
expect "it was backed up first" 2 "$(backups)"
newest=$(find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '2*' | sort | tail -1)
tar --list --file "$newest/recordings.tar" | grep -q test.wav
echo "ok: with its recordings"
expect "health" 200 "$(status $api/health)"

say "Limits by address"
for n in 1 2 3 4 5 6; do
  last=$(status -H "X-Forwarded-For: 203.0.113.$n" -H 'Content-Type: application/json' \
    -d '{"email": "nobody@example.com", "password": "not the password"}' $api/session)
done
expect "a forged address does not avoid the login limit" 429 "$last"
