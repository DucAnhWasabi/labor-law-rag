#!/usr/bin/env bash
# On the public server, from the repository:
#
#   scripts/update_server.sh             newest commit of origin/main
#   scripts/update_server.sh REF         a tag or commit
#   scripts/update_server.sh --rollback  the version before the last update
#
# Backs up the database, builds while the old version still runs, then switches. The images of
# the current and the previous version are kept, so going back builds nothing.
set -euo pipefail

stop() { echo "$*" >&2; exit 1; }

main() {
  cd "$(dirname "$0")/.."
  . scripts/compose.sh
  [ $# -le 1 ] || stop "usage: $0 [REF | --rollback]"
  [ -f .env ] || stop "no .env: run scripts/setup_server.sh first"
  [ -z "$(git status --porcelain --untracked-files=no)" ] || stop "files were changed here: git status"
  mkdir -p .deploy
  exec 9>.deploy/lock
  flock -n 9 || stop "another update is running"

  current=$(git rev-parse HEAD)
  if [ "${1:-}" = --rollback ]; then
    [ -s .deploy/previous ] || stop "no earlier version is recorded"
    target=$(cat .deploy/previous)
  else
    git fetch --quiet --tags origin
    ref=${1:-origin/main}
    target=$(git rev-parse --verify --quiet "$ref^{commit}") || stop "unknown version: $ref"
  fi
  [ "$target" != "$current" ] || stop "already at $(git log -1 --format='%h %s')"

  dc run --rm --no-deps preflight
  scripts/backup.sh
  old=$(git rev-parse --short "$current")
  new=$(git rev-parse --short "$target")
  git checkout --quiet --detach "$target"
  echo "$current" >.deploy/previous
  grep -q '^APP_VERSION=' .env || echo 'APP_VERSION=' >>.env
  sed -i "s/^APP_VERSION=.*/APP_VERSION=$new/" .env
  export APP_VERSION=$new

  echo "$old -> $new"
  for image in api web edge; do
    docker image inspect "labor-law-rag-$image:$new" >/dev/null 2>&1 || { dc build; break; }
  done
  if ! dc up -d --wait --remove-orphans; then
    dc logs --tail 20 preflight init api || true
    stop "The new version did not start. Go back with: scripts/update_server.sh --rollback
If init then says \"Can't locate revision\", restore the backup written above:
  scripts/restore.sh backups/FILE.dump --replace"
  fi
  dc restart prometheus grafana # they read their mounted files only at the start

  for image in api web edge; do # keep this version and the one before
    docker image ls --format '{{.Repository}}:{{.Tag}}' "labor-law-rag-$image" |
      grep -vE ":($old|$new)\$" | xargs -r docker rmi >/dev/null || true
  done
  echo "now running: $(git log -1 --format='%h %s'); go back with $0 --rollback"
}
main "$@"
exit
