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
if command -v cygpath >/dev/null 2>&1; then
    TRACKSYNC_STATE_DIR=$(cygpath -m "$tmp")
fi
# Git Bash cannot apply the Linux mode in release-compose.sh's mkdir branch.
mkdir -p "$TRACKSYNC_STATE_DIR/mlflow"
unset SETLISTER_TRACKING_SALT
systemd-creds() {
    [[ "$*" == "decrypt --with-key=host --name=tracking-salt /opt/tracksync/tracking-salt.cred -" ]] || return 1
    printf '%064d' 1
}
render() (
    source deploy/gcp/release-compose.sh "$1" || return 1
    "${compose[@]}" config --format json
)

render test | python3 -c '
import json, sys
services = json.load(sys.stdin)["services"]
backend = services["backend"]
assert "pot" in services
config_mounts = [v for v in backend["volumes"] if v["target"] == "/home/tracksync/yt-dlp.conf"]
assert len(config_mounts) == 1
assert config_mounts[0]["read_only"] is True
assert "SETLISTER_RECOGNITION_MODE" not in backend["environment"]
assert not any(v["target"].startswith("/opt/tracksync/recognition/") for v in backend["volumes"])
'
check_bundle() {
    render test | python3 -c '
import json, os, sys
services = json.load(sys.stdin)["services"]
backend = services["backend"]
assert "pot" in services
config_mounts = [v for v in backend["volumes"] if v["target"] == "/home/tracksync/yt-dlp.conf"]
assert len(config_mounts) == 1
assert config_mounts[0]["read_only"] is True
env = backend["environment"]
assert env["SETLISTER_RECOGNITION_MODE"] == "suggest"
assert env["SETLISTER_RECOGNITION_BUNDLE"] == "/opt/tracksync/recognition/" + sys.argv[1]
assert env["SETLISTER_RECOGNITION_CHECKPOINT_RIGHTS"] == "true"
assert env["SETLISTER_RECOGNITION_CATALOG_RIGHTS"] == "true"
mounts = [v for v in backend["volumes"] if v["target"] == env["SETLISTER_RECOGNITION_BUNDLE"]]
assert len(mounts) == 1
mount = mounts[0]
assert mount["type"] == "bind" and mount["read_only"] is True
assert mount.get("bind", {}).get("create_host_path", False) is False
expected = os.path.join(os.environ["TRACKSYNC_STATE_DIR"], "recognition", sys.argv[1])
assert os.path.normcase(mount["source"]) == os.path.normcase(expected)
' "$1"
}
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-069"
check_bundle clews-069
rmdir "$TRACKSYNC_STATE_DIR/recognition/clews-069"
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-127"
check_bundle clews-127
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-069"
check_bundle clews-127
rmdir "$TRACKSYNC_STATE_DIR/recognition/clews-069" "$TRACKSYNC_STATE_DIR/recognition/clews-127"
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-129"
check_bundle clews-129
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-069" "$TRACKSYNC_STATE_DIR/recognition/clews-127"
check_bundle clews-129
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-140"
check_bundle clews-140
rmdir "$TRACKSYNC_STATE_DIR/recognition/clews-069" "$TRACKSYNC_STATE_DIR/recognition/clews-127" "$TRACKSYNC_STATE_DIR/recognition/clews-129"
check_bundle clews-140
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-069" "$TRACKSYNC_STATE_DIR/recognition/clews-127" "$TRACKSYNC_STATE_DIR/recognition/clews-129"
rmdir "$TRACKSYNC_STATE_DIR/recognition/clews-140"
check_bundle clews-129
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-140"
render production | python3 -c '
import json, sys
services = json.load(sys.stdin)["services"]
backend = services["backend"]
assert "pot" not in services
assert not any(v["target"] == "/home/tracksync/yt-dlp.conf" for v in backend["volumes"])
assert not any(key.startswith("SETLISTER_RECOGNITION_") for key in backend["environment"])
assert not any(v["target"].startswith("/opt/tracksync/recognition/") for v in backend["volumes"])
'
rmdir "$TRACKSYNC_STATE_DIR/recognition/clews-069" "$TRACKSYNC_STATE_DIR/recognition/clews-127" "$TRACKSYNC_STATE_DIR/recognition/clews-129" "$TRACKSYNC_STATE_DIR/recognition/clews-140"
mkdir -p "$tmp/staging"
printf 'wrong content' > "$tmp/staging/references.npz"
if INSTALL_OWNER= bash deploy/gcp/install-recognition-bundle.sh "$tmp/staging" >"$tmp/install.log" 2>&1; then
    echo "installer accepted a corrupt staging directory" >&2
    exit 1
else
    rc=$?
fi
[[ $rc -eq 1 ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/clews-069" ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/.clews-069.new" ]]
if INSTALL_OWNER= bash deploy/gcp/install-recognition-bundle.sh "$tmp/staging" clews-127 >"$tmp/install-127.log" 2>&1; then
    echo "installer accepted a corrupt clews-127 staging directory" >&2
    exit 1
else
    rc=$?
fi
[[ $rc -eq 1 ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/clews-127" ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/.clews-127.new" ]]
if INSTALL_OWNER= bash deploy/gcp/install-recognition-bundle.sh "$tmp/staging" clews-129 >"$tmp/install-129.log" 2>&1; then
    echo "installer accepted a corrupt clews-129 staging directory" >&2
    exit 1
else
    rc=$?
fi
[[ $rc -eq 1 ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/clews-129" ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/.clews-129.new" ]]
if INSTALL_OWNER= bash deploy/gcp/install-recognition-bundle.sh "$tmp/staging" clews-140 >"$tmp/install-140.log" 2>&1; then
    echo "installer accepted a corrupt clews-140 staging directory" >&2
    exit 1
else
    rc=$?
fi
[[ $rc -eq 1 ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/clews-140" ]]
[[ ! -e "$TRACKSYNC_STATE_DIR/recognition/.clews-140.new" ]]
check_usage() {
    if INSTALL_OWNER= bash deploy/gcp/install-recognition-bundle.sh "$@" >"$tmp/args.log" 2>&1; then
        echo "installer accepted invalid arguments" >&2
        exit 1
    else
        rc=$?
    fi
    [[ $rc -eq 2 ]]
    grep -Fq ' <staging-dir> [clews-069|clews-127|clews-129|clews-140]' "$tmp/args.log"
}
check_usage
check_usage "$tmp/missing"
check_usage "$tmp/staging" ""
check_usage "$tmp/staging" clews-999
check_usage "$tmp/staging" clews-127 extra
echo "recognition release checks passed"
