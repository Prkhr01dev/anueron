#!/bin/sh
# Creates the live server in AWS Lightsail, Mumbai. THIS COSTS MONEY, so the owner says yes first.
# Run it on your own computer: deploy/create-server.sh ~/.ssh/anueron_live.pub
# It uses the AWS profile `anueron`, or the one named in ANUERON_AWS_PROFILE.
set -eu
cd "$(dirname "$0")"
public_key=${1:?name the public half of an RSA SSH key}
# Lightsail wants a different name for each thing, whatever its kind.
server=anueron-server
key=anueron-live
address=anueron-ip
size=small_3_1 # 2 GB memory, 2 vCPUs, 60 GB disk
lightsail() {
  aws lightsail "$@" --profile "${ANUERON_AWS_PROFILE:-anueron}" --region ap-south-1 --output text
}

grep -q '^ssh-rsa ' "$public_key" || { echo "Lightsail takes only a public RSA key."; exit 1; }
my_address=$(curl -fsS --max-time 10 https://checkip.amazonaws.com)
echo "$my_address" | grep -Eq '^[0-9]+(\.[0-9]+){3}$' || { echo "No IPv4 address found."; exit 1; }
[ -z "$(lightsail get-instances --query "instances[?name=='$server'].name")" ] || {
  echo "Stopped: $server exists already."; exit 1; }
price=$(lightsail get-bundles --query "bundles[?bundleId=='$size'].price")

echo "This creates $server for $price US dollars a month plus tax, with a static IP."
printf 'SSH will be open to %s and to the Lightsail website. Type CREATE to go on: ' "$my_address"
read -r answer
[ "$answer" = CREATE ] || { echo "Nothing created."; exit 1; }

lightsail import-key-pair --key-pair-name "$key" \
  --public-key-base64 "$(cat "$public_key")" --query operation.status
# IPv4 only: over IPv6, all visitors could look like one address to the login limits.
lightsail create-instances --instance-names "$server" --availability-zone ap-south-1a \
  --blueprint-id ubuntu_24_04 --bundle-id "$size" --ip-address-type ipv4 \
  --key-pair-name "$key" --user-data file://setup-server.sh \
  --query 'operations[].status'
tries=0
until [ "$(lightsail get-instance-state --instance-name "$server" --query state.name)" = running ]; do
  tries=$((tries + 1))
  [ "$tries" -lt 60 ] || { echo "It did not start in 5 minutes. Look at it in Lightsail."; exit 1; }
  sleep 5
done
# This replaces every rule that Lightsail opened by itself.
lightsail put-instance-public-ports --instance-name "$server" --query operation.status --port-infos "[
  {\"fromPort\": 80, \"toPort\": 80, \"protocol\": \"tcp\", \"cidrs\": [\"0.0.0.0/0\"]},
  {\"fromPort\": 443, \"toPort\": 443, \"protocol\": \"tcp\", \"cidrs\": [\"0.0.0.0/0\"]},
  {\"fromPort\": 22, \"toPort\": 22, \"protocol\": \"tcp\", \"cidrs\": [\"$my_address/32\"],
   \"cidrListAliases\": [\"lightsail-connect\"]}]"
lightsail allocate-static-ip --static-ip-name "$address" --query 'operations[].status'
lightsail attach-static-ip --static-ip-name "$address" --instance-name "$server" \
  --query 'operations[].status'
echo "Address: $(lightsail get-static-ip --static-ip-name "$address" --query staticIp.ipAddress)"
echo "The server now prepares itself, which takes about 5 minutes (docs/DEPLOYMENT.md, section 3)."
