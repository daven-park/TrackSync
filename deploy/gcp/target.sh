# Source from the operator CLI, GitHub runner or VM. Never infer the target from a branch.
select_target() {
    project=tracksync-516502
    zone=asia-northeast3-a
    case "$1" in
        test) instance=tracksync-test; label=tracksync-dev ;;
        production) instance=tracksync-prod; label=tracksync-prod ;;
        *) echo 'Choose test or production' >&2; return 2 ;;
    esac
    export TRACKSYNC_HOST="$label.duckdns.org"
    export TRACKSYNC_ORIGIN="https://$TRACKSYNC_HOST"
}

check_target_dns() {
    local ip a aaaa
    ip=$(gcloud compute instances list --project="$project" --zones="$zone" \
        --filter="name=$instance AND status=RUNNING" \
        --format='value(networkInterfaces[0].accessConfigs[0].natIP)') || return 1
    a=$(dig +tries=2 +time=5 +short "$TRACKSYNC_HOST" A) || return 1
    aaaa=$(dig +tries=2 +time=5 +short "$TRACKSYNC_HOST" AAAA) || return 1
    if [[ ! "$ip" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ || "$a" != "$ip" || -n "$aaaa" ]]; then
        echo "Expected $TRACKSYNC_HOST to resolve only to the running $instance IPv4" >&2
        return 1
    fi
}
