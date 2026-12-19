#!/usr/bin/env bash
# Read only. No secret values are retrieved.
set -euo pipefail
project=tracksync-516502
environment=repos/daven-park/TrackSync/environments/production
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
    for key in GCP_WIF_PROVIDER GCP_RELEASE_ACCOUNT TRACKSYNC_HOST SETLISTER_SMTP_HOST SETLISTER_MAIL_FROM; do
        grep -Fxq "$key" <<<"$variables" || missing "$key"
    done
    for key in SETLISTER_JWT_SECRET SETLISTER_SESSION_SECRET SETLISTER_SMTP_USER SETLISTER_SMTP_PASSWORD; do
        grep -Fxq "$key" <<<"$secrets" || missing "$key"
    done
else
    missing 'production environment with reviewers'
fi
ip=$(gcloud compute instances list --project="$project" --filter='name=tracksync-prod AND status=RUNNING' --format='value(networkInterfaces[0].accessConfigs[0].natIP)')
[[ -n "$ip" ]] || missing 'running production VM with IPv4'
[[ "$failed" == 0 ]] || exit 1
host=$(gh api "$environment/variables/TRACKSYNC_HOST" --jq .value)
[[ "$host" =~ ^([a-z0-9][a-z0-9-]*\.)+[a-z]{2,}$ ]] || exit 1
curl --resolve "$host:443:$ip" -fsS --max-time 15 "https://$host/api/health" |
    python3 -c 'import json,sys; assert json.load(sys.stdin)["status"]=="ok"'
curl -fsS --max-time 15 "https://$host/login" >/dev/null
echo 'Release checks passed'
