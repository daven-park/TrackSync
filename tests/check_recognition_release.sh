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
config_mounts = [v for v in backend["volumes"] if v["target"] == "/home/tracksync/.config/yt-dlp/config"]
assert len(config_mounts) == 1
assert config_mounts[0]["read_only"] is True
assert "SETLISTER_RECOGNITION_MODE" not in backend["environment"]
assert not any(v["target"] == "/opt/tracksync/recognition/clews-069" for v in backend["volumes"])
'
mkdir -p "$TRACKSYNC_STATE_DIR/recognition/clews-069"
render test | python3 -c '
import json, os, sys
services = json.load(sys.stdin)["services"]
backend = services["backend"]
assert "pot" in services
config_mounts = [v for v in backend["volumes"] if v["target"] == "/home/tracksync/.config/yt-dlp/config"]
assert len(config_mounts) == 1
assert config_mounts[0]["read_only"] is True
env = backend["environment"]
assert env["SETLISTER_RECOGNITION_MODE"] == "suggest"
assert env["SETLISTER_RECOGNITION_BUNDLE"] == "/opt/tracksync/recognition/clews-069"
assert env["SETLISTER_RECOGNITION_CHECKPOINT_RIGHTS"] == "true"
assert env["SETLISTER_RECOGNITION_CATALOG_RIGHTS"] == "true"
mounts = [v for v in backend["volumes"] if v["target"] == env["SETLISTER_RECOGNITION_BUNDLE"]]
assert len(mounts) == 1
mount = mounts[0]
assert mount["type"] == "bind" and mount["read_only"] is True
assert mount.get("bind", {}).get("create_host_path", False) is False
expected = os.path.join(os.environ["TRACKSYNC_STATE_DIR"], "recognition", "clews-069")
assert os.path.normcase(mount["source"]) == os.path.normcase(expected)
'
render production | python3 -c '
import json, sys
services = json.load(sys.stdin)["services"]
backend = services["backend"]
assert "pot" not in services
assert not any(v["target"] == "/home/tracksync/.config/yt-dlp/config" for v in backend["volumes"])
assert not any(key.startswith("SETLISTER_RECOGNITION_") for key in backend["environment"])
assert not any(v["target"] == "/opt/tracksync/recognition/clews-069" for v in backend["volumes"])
'
rmdir "$TRACKSYNC_STATE_DIR/recognition/clews-069"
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
for args in "" "$tmp/missing"; do
    if INSTALL_OWNER= bash deploy/gcp/install-recognition-bundle.sh ${args:+"$args"} >"$tmp/args.log" 2>&1; then
        echo "installer accepted invalid arguments" >&2
        exit 1
    else
        rc=$?
    fi
    [[ $rc -eq 2 ]]
done
echo "recognition release checks passed"
