#!/usr/bin/env bash
# Backs up the production database while it runs:  scripts/backup.sh [folder]
# Writes <folder>/laborlaw-<UTC time>.dump (pg_dump custom format) and its .sha256.
# The file holds user feedback, so treat it as private. Default folder: backups/ (not in git).
# Another env file than .env: COMPOSE_ENV_FILES=/path/to/env scripts/backup.sh
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash on Windows: leave container paths alone
umask 077
dir=${1:-$(dirname "$0")/../backups}
mkdir -p "$dir"
dir=$(cd "$dir" && pwd)
cd "$(dirname "$0")/.."
dc() { docker compose -f compose.prod.yml "$@"; }

file="$dir/laborlaw-$(date -u +%Y%m%dT%H%M%SZ).dump"
trap 'rm -f "$file.part"' EXIT
dc exec -T db sh -c 'exec pg_dump -Fc --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  </dev/null >"$file.part"
# A dump cut short has no readable table of contents.
dc exec -T db pg_restore --list <"$file.part" | grep -q 'TABLE DATA public chunks' ||
  { echo "the dump has no chunks table: not kept" >&2; exit 1; }
mv "$file.part" "$file"
(cd "$dir" && sha256sum "$(basename "$file")" >"$(basename "$file").sha256")
echo "wrote $file ($(wc -c <"$file") bytes)"
