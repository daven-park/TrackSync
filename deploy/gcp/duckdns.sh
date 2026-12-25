#!/usr/bin/env bash
# Register the selected label in DuckDNS first. Preview with test or production.
# Append --apply to enter the DuckDNS token at the prompt or pipe it on stdin.
set +x
set -euo pipefail
source "$(dirname "$0")/target.sh"
select_target "${1-}"
[[ $# == 1 || ( $# == 2 && $2 == --apply ) ]] || exit 2
ip=$(gcloud compute addresses describe "$instance" --region=asia-northeast3 \
    --project="$project" --format='value(address)')
python3 - "$ip" <<'PY'
import ipaddress, sys
try:
    ip = ipaddress.IPv4Address(sys.argv[1])
except ValueError:
    sys.exit("Missing or invalid reserved IPv4")
if not ip.is_global or ip.is_multicast:
    sys.exit("Expected a public unicast IPv4")
PY
printf '%s -> %s (%s)\n' "$TRACKSYNC_HOST" "$ip" "$instance"
[[ $# == 2 ]] || exit 0
unset token
IFS= read -rs -p 'DuckDNS token: ' token || [[ -n "$token" ]]
[[ "$token" =~ ^[A-Za-z0-9-]+$ ]] || exit 2
# Feed the URL via stdin so it never appears in the curl process arguments.
reply=$(printf 'url = "https://www.duckdns.org/update?domains=%s&token=%s&ip=%s"\n' \
    "$label" "$token" "$ip" | curl -q --fail --silent --max-time 20 --config -)
unset token
[[ "$reply" == OK ]] || { echo 'DuckDNS rejected the update' >&2; exit 1; }
echo "Updated $TRACKSYNC_HOST. Wait for DNS propagation before releasing."
