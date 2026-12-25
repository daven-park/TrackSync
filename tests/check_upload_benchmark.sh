#!/usr/bin/env bash
set -euo pipefail
uv run python deploy/benchmark_upload.py --seconds 5 --jobs 1 | python3 -c '
import json,sys
report=json.load(sys.stdin)
assert report["completed"]==1 and report["seconds"]>0 and report["rss_mib"]>0
assert report["status_p95_ms"]>0 and report["data_mib"]>0
print(report)
'
source_audio=$(mktemp)
trap 'rm -f "$source_audio"' EXIT
ffmpeg -v error -y -f lavfi -i sine=duration=2 -f wav "$source_audio"
uv run python deploy/benchmark_upload.py --input "$source_audio" --seconds 5 --jobs 3 | python3 -c '
import json,sys
report=json.load(sys.stdin)
assert report["completed"]==3 and report["queued_observed"]
assert report["audio_seconds"]==15
print(report)
'
