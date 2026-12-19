#!/usr/bin/env bash
set -euo pipefail
bash -n deploy/check_video.sh
if bash deploy/check_video.sh 'not-an-id'; then exit 1; fi
image=$(docker build -q -f deploy/probe.Dockerfile deploy)
docker run --rm --network none --entrypoint python "$image" -c 'import yt_dlp_ejs, yt_dlp, subprocess; subprocess.run(["node","--version"],check=True)'
