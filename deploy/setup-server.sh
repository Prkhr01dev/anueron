#!/bin/sh
# Prepares a new Ubuntu 24.04 server. deploy/create-server.sh hands it to Lightsail, which runs it
# once as root. It holds no secret. Its log is /var/log/cloud-init-output.log on the server.
set -eu
export DEBIAN_FRONTEND=noninteractive

# SSH keys only.
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' \
  > /etc/ssh/sshd_config.d/00-anueron.conf
# Ubuntu starts ssh through its socket, so the service may not be running yet.
systemctl try-reload-or-restart ssh

# Spare memory for building the screens.
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# Logs go after 14 days (SECURITY, section 11).
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nStorage=persistent\nMaxRetentionSec=14day\nMaxFileSec=1day\nSystemMaxUse=1G\n' \
  > /etc/systemd/journald.conf.d/anueron.conf
systemctl restart systemd-journald

# Docker, from its own repository: https://docs.docker.com/engine/install/ubuntu/
apt-get update
apt-get upgrade --yes
apt-get install --yes ca-certificates curl git
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install --yes docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
usermod --append --groups docker ubuntu

touch /var/lib/anueron-ready
# Starts the updated system.
shutdown --reboot +1
