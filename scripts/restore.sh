#!/usr/bin/env bash
# Restores a backup into a new, empty database and checks it:
#
#   scripts/restore.sh FILE            restore, check, drop the copy: is this backup good?
#   scripts/restore.sh FILE --replace  restore, check, then switch the product to it
#
# The check (app.evaluation.vectors) counts the chunks and compares the top-8 of the 56 dev
# questions with the frozen run; no model, no LLM call. A backup that fails it never
# replaces anything. --replace keeps the old database under another name and prints it.
# Another env file than .env: COMPOSE_ENV_FILES=/path/to/env scripts/restore.sh ...
set -euo pipefail
export MSYS_NO_PATHCONV=1
[ $# -ge 1 ] && [ -f "$1" ] || { echo "usage: $0 FILE [--replace]" >&2; exit 2; }
[ $# -eq 1 ] || [ "$2" = --replace ] || { echo "unknown option: $2" >&2; exit 2; }
file=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
replace=${2:-}
cd "$(dirname "$0")/.."
dc() { docker compose -f compose.prod.yml "$@"; }
sql() { # database, statement
  dc exec -T db sh -c 'exec psql -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$0" -c "$1"' \
    "$1" "$2" </dev/null | tr -d '\r'
}
rows() {
  for t in chunks feedback llm_usage_hourly; do
    printf '%s=%s ' "$t" "$(sql "$1" "SELECT count(*) FROM $t")"
  done
  echo
}

if [ -f "$file.sha256" ]; then
  (cd "$(dirname "$file")" && sha256sum --check --quiet "$(basename "$file").sha256")
  echo "sha256 ok"
fi
live=$(dc exec -T db printenv POSTGRES_DB </dev/null | tr -d '\r')
stamp=$(date -u +%Y%m%d_%H%M%S)
new="restore_$stamp"
sql postgres "CREATE DATABASE $new TEMPLATE template0"
drop() { sql postgres "DROP DATABASE IF EXISTS $new WITH (FORCE)"; }
trap drop EXIT

dc exec -T db sh -c 'exec pg_restore --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d "$0"' \
  "$new" <"$file"
echo "restored into the empty database $new"
echo "  live:     $(rows "$live" 2>/dev/null || echo 'cannot be read')"
echo "  restored: $(rows "$new")"
dc run --rm -T --no-deps -e PGDATABASE="$new" -e LLM_PROVIDER=fake -e METRICS_PORT=0 api \
  python -m app.evaluation.vectors check </dev/null

if [ "$replace" != --replace ]; then
  echo "backup is good; the copy is dropped, nothing was replaced"
  exit 0
fi
old="${live}_before_$stamp"
dc stop api
sql postgres "ALTER DATABASE $live RENAME TO $old"
sql postgres "ALTER DATABASE $new RENAME TO $live"
trap - EXIT
dc up -d --wait
echo "now serving the backup. Previous data: database $old. When it is no longer needed:"
echo "  docker compose -f compose.prod.yml exec db sh -c 'psql -U \$POSTGRES_USER -d postgres -c \"DROP DATABASE $old\"'"
