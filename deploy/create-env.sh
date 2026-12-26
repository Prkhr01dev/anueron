#!/bin/sh
# Makes .env on a new server and fills in the values that only have to be random. It prints none
# of them. Run it once: deploy/create-env.sh your-name.duckdns.org
set -eu
cd "$(dirname "$0")/.."
host=${1:?name the host, without https://}
case $host in *[!a-z0-9.-]*) echo "Not a host name: $host"; exit 1 ;; esac
[ ! -e .env ] || { echo "Stopped: .env exists. New keys would make saved data unreadable."; exit 1; }
umask 077
trap 'rm -f .env.new' EXIT
cp .env.example .env.new
put() { sed -i "s|^$1=.*|$1=$2|" .env.new; }
put SITE_HOST "$host"
for name in POSTGRES_PASSWORD APP_DATABASE_PASSWORD VOICE_TOOL_TOKEN WHATSAPP_VERIFY_TOKEN FRONT_SECRET; do
  put "$name" "$(openssl rand -hex 32)"
done
for name in PHONE_ENCRYPTION_KEY PHONE_HASH_KEY; do put "$name" "$(openssl rand -base64 32)"; done
mv .env.new .env
echo "Made .env. Calls, messages and sign-up are off."
