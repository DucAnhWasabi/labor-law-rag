# Sourced by the other scripts, from the repository root: `dc` is docker compose with the right
# files. A server names them in .env (COMPOSE_FILE, see setup_server.sh); otherwise it is
# compose.prod.yml alone.
files="-f compose.prod.yml"
if [ -n "${COMPOSE_FILE:-}" ] || grep -qs '^COMPOSE_FILE=.' "${COMPOSE_ENV_FILES:-.env}"; then
  files=
fi
dc() { docker compose $files "$@"; }
