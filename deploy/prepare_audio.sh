#!/usr/bin/env bash
# bash deploy/prepare_audio.sh recording.mkv upload.m4a [zero-based audio track]
set -euo pipefail
track=${3:-0}
[[ -f ${1:-} && ${2:-} == *.m4a && ! -e $2 && "$track" =~ ^[0-9]+$ ]] || {
    echo "Expected an existing input, a new .m4a path and an optional audio track number" >&2
    exit 2
}
temp=$(mktemp "$2.XXXXXXXX")
trap 'rm -f "$temp"' EXIT
ffmpeg -nostdin -v error -y -protocol_whitelist file -i "file:$1" -map "0:a:$track" \
    -map_metadata -1 -map_chapters -1 -ar 32000 -ac 1 -c:a aac -b:a 96k -f ipod "$temp"
bytes=$(wc -c < "$temp")
if (( bytes > 500 * 1024 * 1024 )); then
    echo "Audio exceeds the 500 MiB upload limit" >&2
    exit 1
fi
ln "$temp" "$2"
