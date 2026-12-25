#!/usr/bin/env bash
set -euo pipefail
dir=$(mktemp -d)
trap 'rm -f "$dir/source.mkv" "$dir/show.m4a" "$dir/bad.m4a"; rmdir "$dir"' EXIT
ffmpeg -v error -f lavfi -i sine=duration=3 -f lavfi -i sine=frequency=220:duration=3 -map 0:a -map 1:a "$dir/source.mkv"
bash deploy/prepare_audio.sh "$dir/source.mkv" "$dir/show.m4a" 1
ffprobe -v error -show_streams -of json "$dir/show.m4a" | python3 -c '
import json,sys
s,=json.load(sys.stdin)["streams"]
assert s["codec_name"]=="aac" and s["channels"]==1 and s["sample_rate"]=="32000"
assert abs(float(s["duration"])-3)<0.1
'
if bash deploy/prepare_audio.sh "$dir/source.mkv" "$dir/show.m4a"; then exit 1; fi
if bash deploy/prepare_audio.sh "$dir/source.mkv" "$dir/bad.m4a" 2; then exit 1; fi
[[ ! -e "$dir/bad.m4a" && -s "$dir/show.m4a" ]] || exit 1
