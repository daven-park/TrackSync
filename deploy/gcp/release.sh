#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/target.sh"
select_target "${1-}"
[[ "$(hostname -s)" == "$instance" ]] || { echo 'Wrong deployment VM' >&2; exit 1; }
export TRACKSYNC_STATE_DIR=/srv/tracksync-state TRACKSYNC_MODEL_DIR=/opt/tracksync/models
export COMPOSE_DISABLE_ENV_FILE=1
[[ "$TRACKSYNC_RELEASE_TAG" =~ ^[a-f0-9]{40}$ ]] || exit 1
[[ "$TRACKSYNC_HOST" =~ ^([a-z0-9][a-z0-9-]*\.)+[a-z]{2,}$ ]] || exit 1
[[ ${#SETLISTER_SESSION_SECRET} -ge 32 && ${#SETLISTER_JWT_SECRET} -ge 32 ]] || exit 1
[[ "$SETLISTER_SESSION_SECRET" != "$SETLISTER_JWT_SECRET" ]] || exit 1
mountpoint -q "$TRACKSYNC_STATE_DIR"
exec 9>/run/tracksync-release.lock
flock -n 9
compose=(docker compose -p tracksync -f deploy/compose.yaml -f deploy/compose.smtp.yaml -f deploy/gcp/compose.yaml)
"${compose[@]}" config --quiet
"${compose[@]}" build
db="$TRACKSYNC_STATE_DIR/app/setlister.db"
if [[ -f "$db" ]]; then
    active=$(sqlite3 -readonly "$db" "SELECT count(*) FROM sources WHERE status NOT IN ('done','failed','partial');")
    [[ "$active" == 0 ]] || { echo 'Active jobs, release deferred' >&2; exit 1; }
fi
"${compose[@]}" up -d --no-build --wait --wait-timeout 180
curl -fsS --retry 12 --retry-all-errors --retry-delay 5 --max-time 10 "https://$TRACKSYNC_HOST/api/health" |
    python3 -c 'import json,sys; assert json.load(sys.stdin)["status"]=="ok"'
curl -fsS --max-time 15 "https://$TRACKSYNC_HOST/login" >/dev/null
