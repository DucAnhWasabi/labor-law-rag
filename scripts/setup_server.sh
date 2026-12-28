#!/usr/bin/env bash
# Prepares an empty Ubuntu LTS server (x86-64) for the public site:
#
#   sudo scripts/setup_server.sh
#
# Docker, firewall (SSH, 80, 443), automatic security updates, swap, and .env with random
# passwords. Safe to run again: it changes only what is missing and never an existing .env.
# Starts nothing. Next: docs/deploy-public.md.
set -euo pipefail

SWAP_GB=4
REBOOT_AT=20:00 # server time, usually UTC: 03:00 in Vietnam
DOCKER_KEY=9DC858229FC7DD38854AE2D88D81803C0EBFCD88

say() { printf '\n== %s\n' "$*"; }
stop() { echo "$*" >&2; exit 1; }

main() {
  [ "$(id -u)" -eq 0 ] || stop "run it with sudo"
  . /etc/os-release
  [ "$ID" = ubuntu ] && [[ $VERSION == *LTS* ]] || stop "needs Ubuntu LTS, this is $PRETTY_NAME"
  [ "$(dpkg --print-architecture)" = amd64 ] || stop "needs an x86-64 machine"
  cd "$(dirname "$0")/.."
  [ -f compose.public.yml ] || stop "run it from a clone of the repository"
  export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
  apt=(apt-get -y -q -o DPkg::Lock::Timeout=600 -o Dpkg::Options::=--force-confold)

  say "Security updates and basic packages"
  "${apt[@]}" update
  "${apt[@]}" upgrade
  "${apt[@]}" install ca-certificates curl git gnupg openssl ufw unattended-upgrades

  say "Automatic security updates, with a restart at $REBOOT_AT when one needs it"
  cat >/etc/apt/apt.conf.d/52labor-law-rag <<CONF
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "$REBOOT_AT";
CONF
  systemctl enable --now unattended-upgrades

  say "Docker, from Docker's own repository"
  if dpkg -s docker.io >/dev/null 2>&1; then
    stop "Ubuntu's docker.io package is installed. Remove it first: apt-get remove docker.io"
  fi
  if ! dpkg -s docker-ce docker-compose-plugin docker-buildx-plugin >/dev/null 2>&1; then
    key=$(mktemp)
    curl -fsSL --retry 5 -o "$key" https://download.docker.com/linux/ubuntu/gpg
    grep -q "^fpr:*$DOCKER_KEY:" <<<"$(gpg --show-keys --with-colons "$key")" ||
      stop "the key of Docker's repository is not the expected one"
    install -D -m 644 "$key" /etc/apt/keyrings/docker.asc
    rm -f "$key"
    cat >/etc/apt/sources.list.d/docker.sources <<CONF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $VERSION_CODENAME
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
CONF
    "${apt[@]}" update
    "${apt[@]}" install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  fi
  systemctl enable --now docker
  user=${SUDO_USER:-root}
  if [ "$user" != root ] && ! grep -qw docker <<<"$(id -nG "$user")"; then
    usermod -aG docker "$user"
    echo "$user may use docker after the next login"
  fi

  say "Swap: $SWAP_GB GB, for the first start and for building"
  if [ -z "$(swapon --noheadings --show)" ]; then
    [ -f /swapfile ] || { fallocate -l "${SWAP_GB}G" /swapfile.new; chmod 600 /swapfile.new
      mkswap /swapfile.new; mv /swapfile.new /swapfile; }
    swapon /swapfile
  fi
  if [ -f /swapfile ] && ! grep -q '^/swapfile ' /etc/fstab; then
    echo '/swapfile none swap sw 0 0' >>/etc/fstab
  fi
  echo 'vm.swappiness = 10' >/etc/sysctl.d/60-labor-law-rag.conf
  sysctl -q --load /etc/sysctl.d/60-labor-law-rag.conf

  say "Firewall: SSH, 80 and 443"
  # The port sshd really uses, or this would lock you out. Socket activation has its own list.
  ports=$( { sshd -T 2>/dev/null | awk '$1 == "port" { print $2 }'
    systemctl show ssh.socket -p Listen 2>/dev/null | grep -oE ':[0-9]+ ' | tr -d ': '; } | sort -u)
  for port in ${ports:-22}; do ufw allow "$port/tcp" >/dev/null; done
  ufw allow 80/tcp >/dev/null
  ufw allow 443/tcp >/dev/null
  ufw default deny incoming >/dev/null
  ufw default allow outgoing >/dev/null
  ufw --force enable
  ufw status

  say ".env"
  owner=$(stat -c %U:%G .)
  if [ -f .env ]; then
    echo "kept as it is"
  else
    umask 077
    cat >.env <<CONF
COMPOSE_FILE=compose.prod.yml:compose.public.yml
# Bare name, no https://. It must point to this server (A record) and have no AAAA record.
PUBLIC_DOMAIN=
# Key of https://console.groq.com/keys
LLM_API_KEY=
# Shown when the answers of the day are used up. Empty: no link.
DEMO_VIDEO_URL=
POSTGRES_PASSWORD=$(openssl rand -hex 24)
GRAFANA_ADMIN_PASSWORD=$(openssl rand -hex 24)
# Image tag, written by update_server.sh.
APP_VERSION=$(git -c safe.directory='*' rev-parse --short HEAD)
CONF
    chown "$owner" .env
    echo "written, with random passwords. Fill in PUBLIC_DOMAIN and LLM_API_KEY."
  fi

  say "Done"
  docker --version
  docker compose version
  if [ -f /var/run/reboot-required ]; then echo "An update needs a restart: sudo reboot"; fi
}
main "$@"
exit
