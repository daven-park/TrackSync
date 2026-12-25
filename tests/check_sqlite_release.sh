#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export COMPOSE_DISABLE_ENV_FILE=1 TRACKSYNC_HOST=tracksync.example.test
export TRACKSYNC_MODEL_DIR=/tmp/model TRACKSYNC_RELEASE_TAG=$(printf '%040d' 1)
export SETLISTER_JWT_SECRET=fixture SETLISTER_SESSION_SECRET=fixture
export SETLISTER_SMTP_HOST=smtp.example.test SETLISTER_MAIL_FROM=user@example.test
export SETLISTER_SMTP_USER=test SETLISTER_SMTP_PASSWORD=test
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export TRACKSYNC_STATE_DIR="$tmp"
unset SETLISTER_TRACKING_SALT
systemd-creds() {
    [[ "$*" == "decrypt --with-key=host --name=tracking-salt /opt/tracksync/tracking-salt.cred -" ]] || return 1
    printf '%064d' 1
}
# Exercise both releases without contacting the VM or starting containers.
render() (
    source deploy/gcp/release-compose.sh "$1" || return 1
    "${compose[@]}" config --format json
)
render production | python3 -c '
import sys,json
services=json.load(sys.stdin)["services"]
assert "mlflow" not in services
assert "SETLISTER_TRACKING_URI" not in services["backend"]["environment"]
'
render test | python3 -c '
import sys,json,os
s=json.load(sys.stdin)["services"]
backend=s["backend"]
env=backend["environment"]
assert env["SETLISTER_TRACKING_URI"]=="http://mlflow:5000"
assert env["SETLISTER_TRACKING_SALT"]=="1".zfill(64)
assert env["SETLISTER_GIT_SHA"]==os.environ["TRACKSYNC_RELEASE_TAG"]
assert env["SETLISTER_SMTP_STARTTLS"]=="1" and "SETLISTER_YOUTUBE_API_KEY" in env
assert backend["command"][-1]=="--dev"
assert any(v["source"].endswith("/scripts/live_tracking.py") and v["read_only"] for v in backend["volumes"])
m=s["mlflow"]
assert "--backend-store-uri=sqlite:////mlflow/mlflow.db" in m["command"]
assert os.path.samefile(m["volumes"][0]["source"], os.path.join(os.environ["TRACKSYNC_STATE_DIR"], "mlflow"))
assert m["volumes"][0]["target"] == "/mlflow"
assert "--artifacts-destination=/mlflow/artifacts" in m["command"]
assert m["ports"][0]["host_ip"]=="127.0.0.1"
'
systemd-creds() { return 1; }
if render test >/dev/null 2>&1; then exit 1; fi
grep -Eq 'git archive .*scripts/live_tracking.py' .github/workflows/release.yml
