#!/usr/bin/env bash
# Read only. No secret values are retrieved.
set -euo pipefail
source "$(dirname "$0")/target.sh"
select_target "${1-production}"
environment=repos/daven-park/TrackSync/environments/${1-production}
failed=0
missing() {
    printf 'Missing: %s\n' "$1" >&2
    failed=1
}
services=$(gcloud services list --enabled --project="$project" --format='value(config.name)')
for api in compute iam iamcredentials iap oslogin cloudresourcemanager sts; do
    grep -Fxq "$api.googleapis.com" <<<"$services" || missing "$api API"
done
reviewers=$(gh api "$environment" --jq '[.protection_rules[] | select(.type=="required_reviewers") | .reviewers[]] | length') || reviewers=0
if [[ "$reviewers" =~ ^[1-9][0-9]*$ ]]; then
    variables=$(gh api "$environment/variables" --paginate --jq '.variables[].name')
    secrets=$(gh api "$environment/secrets" --paginate --jq '.secrets[].name')
    for key in GCP_WIF_PROVIDER GCP_RELEASE_ACCOUNT SETLISTER_SMTP_HOST SETLISTER_MAIL_FROM; do
        grep -Fxq "$key" <<<"$variables" || missing "$key"
    done
    for key in SETLISTER_JWT_SECRET SETLISTER_SESSION_SECRET SETLISTER_SMTP_USER SETLISTER_SMTP_PASSWORD; do
        grep -Fxq "$key" <<<"$secrets" || missing "$key"
    done
else
    missing "$environment with reviewers"
fi
[[ "$failed" == 0 ]] || exit 1
check_target_dns
curl -fsS --max-time 15 "$TRACKSYNC_ORIGIN/api/health" |
    python3 -c 'import json,sys; assert json.load(sys.stdin)["status"]=="ok"'
curl -fsS --max-time 15 "$TRACKSYNC_ORIGIN/login" >/dev/null
echo 'Release checks passed'
