#!/bin/sh
# Runs before anything else in compose.public.yml. The database and Grafana start only if it
# succeeds. It names what is wrong and never prints a value.
bad=0
fail() { echo "REFUSED: $1" >&2; bad=1; }

check_password() { # name, value
  lower=$(printf %s "$2" | tr '[:upper:]' '[:lower:]')
  case $lower in
    *laborlaw* | *password* | *matkhau* | *postgres* | *grafana* | *admin* | *changeme* | *change-me* | *123456* | *qwerty*)
      fail "$1 is a default or contains a common word" ;;
  esac
  [ "${#2}" -ge 16 ] || fail "$1 is shorter than 16 characters"
  distinct=$(printf %s "$2" | fold -w1 | sort -u | wc -l)
  [ "$distinct" -ge 6 ] || fail "$1 repeats the same few characters"
}

check_password POSTGRES_PASSWORD "$POSTGRES_PASSWORD"
check_password GRAFANA_ADMIN_PASSWORD "$GRAFANA_ADMIN_PASSWORD"
[ "$POSTGRES_PASSWORD" != "$GRAFANA_ADMIN_PASSWORD" ] ||
  fail "POSTGRES_PASSWORD and GRAFANA_ADMIN_PASSWORD are the same"

# A bare host name with a dot: no https://, port, path, space or IP address.
printf %s "$PUBLIC_DOMAIN" | grep -Eq '^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]$' ||
  fail "PUBLIC_DOMAIN must be a bare name in small letters, such as my-app.duckdns.org"

if [ "$bad" -ne 0 ]; then
  echo "Nothing was started. Make a password with: openssl rand -hex 24" >&2
  exit 1
fi
echo "configuration accepted"
