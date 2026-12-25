#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
gcloud() {
    [[ "$*" == *"--project=tracksync-516502"* ]] || return 2
    case "$1" in
        services) printf '%s.googleapis.com\n' compute iam iamcredentials iap oslogin cloudresourcemanager sts ;;
        compute) [[ "$*" == *"name=$vm AND status=RUNNING"* ]] || return 2; echo "192.0.2.1" ;;
        *) return 2 ;;
    esac
}
gh() {
    [[ "$2" == */environments/"$target"* ]] || return 2
    case "$2" in
        */variables) printf '%s\n' GCP_WIF_PROVIDER GCP_RELEASE_ACCOUNT SETLISTER_SMTP_HOST SETLISTER_MAIL_FROM ;;
        */secrets) printf '%s\n' SETLISTER_JWT_SECRET SETLISTER_SESSION_SECRET SETLISTER_SMTP_USER SETLISTER_SMTP_PASSWORD ;;
        */production|*/test) echo "${APPROVERS:-1}" ;;
        *) return 2 ;;
    esac
}
curl() {
    [[ "$*" == *"https://$expected_host/"* ]] || return 2
    case "$*" in
        *api/health*) echo '{"status":"ok"}' ;;
        */login*) return 0 ;;
        *) return 2 ;;
    esac
}
dig() {
    [[ "$*" == *"$expected_host"* ]] || return 2
    if [[ "${!#}" == A ]]; then echo "${answer:-192.0.2.1}"; else echo "${v6:-}"; fi
}
export -f gcloud gh curl dig
for target in production test; do
    export target
    if [[ "$target" == production ]]; then
        export vm=tracksync-prod expected_host=tracksync-prod.duckdns.org
    else
        export vm=tracksync-test expected_host=tracksync-dev.duckdns.org
    fi
    bash deploy/gcp/readiness.sh "$target"
    if APPROVERS=0 bash deploy/gcp/readiness.sh "$target"; then exit 1; fi
    if answer=192.0.2.2 bash deploy/gcp/readiness.sh "$target"; then exit 1; fi
    if v6=::1 bash deploy/gcp/readiness.sh "$target"; then exit 1; fi
done
if bash deploy/gcp/readiness.sh typo; then exit 1; fi
