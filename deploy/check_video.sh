#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[[ ${1:-} =~ ^[A-Za-z0-9_-]{11}$ ]] || exit 2
image=$(docker build -q -f probe.Dockerfile .)
docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges \
    --memory=768m --cpus=1 --pids-limit=128 --tmpfs /tmp:size=64m -e HOME=/tmp "$image" "$1"
