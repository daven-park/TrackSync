#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
gcloud() {
    [[ "$*" == *"--project=tracksync-516502"* ]] || return 2
    case "$1" in
        services) printf '%s.googleapis.com\n' compute iam iamcredentials iap oslogin cloudresourcemanager sts ;;
        compute) echo "192.0.2.1" ;;
        *) return 2 ;;
    esac
}
gh() {
    case "$2" in
        */variables/TRACKSYNC_HOST) echo tracksync.example.test ;;
        */variables) printf '%s\n' GCP_WIF_PROVIDER GCP_RELEASE_ACCOUNT TRACKSYNC_HOST SETLISTER_SMTP_HOST SETLISTER_MAIL_FROM ;;
        */secrets) printf '%s\n' SETLISTER_JWT_SECRET SETLISTER_SESSION_SECRET SETLISTER_SMTP_USER SETLISTER_SMTP_PASSWORD ;;
        */production) echo "${APPROVERS:-1}" ;;
        *) return 2 ;;
    esac
}
curl() {
    case "$*" in
        *api/health*) echo '{"status":"ok"}' ;;
        */login*) return 0 ;;
        *) return 2 ;;
    esac
}
export -f gcloud gh curl
bash deploy/gcp/readiness.sh
if APPROVERS=0 bash deploy/gcp/readiness.sh; then exit 1; fi
