#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export log="$tmp/calls"
gcloud() {
    [[ "$*" == *--project=tracksync-516502* ]] || return 2
    case "$*" in
        "compute addresses describe $expected_vm "*--region=asia-northeast3*) echo "${address:-8.8.8.8}" ;;
        *) return 2 ;;
    esac
}
curl() {
    # Test fixture only. Never use a live token or make an HTTP request.
    [[ "$*" != *fixture-token* && "$*" == *'--config -'* ]] || return 2
    grep -Fxq "url = \"https://www.duckdns.org/update?domains=$expected_label&token=fixture-token&ip=8.8.8.8\"" || return 2
    echo updated >> "$log"
    echo "${reply:-OK}"
}
export -f gcloud curl
for env in test production; do
    if [[ "$env" == test ]]; then
        export expected_vm=tracksync-test expected_label=tracksync-dev
    else
        export expected_vm=tracksync-prod expected_label=tracksync-prod
    fi
    : > "$log"
    bash deploy/gcp/duckdns.sh "$env" | grep -F "$expected_label.duckdns.org -> 8.8.8.8"
    [[ ! -s "$log" ]]
    bash deploy/gcp/duckdns.sh "$env" --apply <<<fixture-token > "$tmp/out" 2>&1
    [[ $(cat "$log") == updated ]]
    if grep -q fixture-token "$tmp/out"; then exit 1; fi
    if reply=KO bash deploy/gcp/duckdns.sh "$env" --apply <<<fixture-token; then exit 1; fi
    : > "$log"
    if bash deploy/gcp/duckdns.sh "$env" --apply <<<'extra&clear=true'; then exit 1; fi
    if address=127.0.0.1 bash deploy/gcp/duckdns.sh "$env" --apply <<<fixture-token; then exit 1; fi
    [[ ! -s "$log" ]]
done
if bash deploy/gcp/duckdns.sh prod --apply <<<fixture-token; then exit 1; fi
if bash deploy/gcp/duckdns.sh test --wrong; then exit 1; fi
[[ ! -s "$log" ]]

# A stale production origin in the shell must never leak into test redirects.
source deploy/gcp/target.sh
export COMPOSE_DISABLE_ENV_FILE=1 TRACKSYNC_MODEL_DIR=/tmp/model TRACKSYNC_STATE_DIR=/tmp/state
export SETLISTER_SESSION_SECRET=fixture SETLISTER_JWT_SECRET=fixture
for env in production test; do
    select_target "$env"
    if [[ "$env" == production ]]; then
        expected=tracksync-prod.duckdns.org
    else
        expected=tracksync-dev.duckdns.org
    fi
    docker compose -f deploy/compose.yaml -f deploy/gcp/compose.yaml config --format json |
        python3 -c '
import json,sys
services=json.load(sys.stdin)["services"]
assert services["proxy"]["environment"]["TRACKSYNC_HOST"] == sys.argv[1]
assert services["backend"]["environment"]["SETLISTER_FRONTEND_URL"] == "https://" + sys.argv[1]
' "$expected"
done
hostname() { echo tracksync-test; }
export -f hostname
if bash deploy/gcp/release.sh production > "$tmp/out" 2>&1; then exit 1; fi
grep -Fx 'Wrong deployment VM' "$tmp/out"
