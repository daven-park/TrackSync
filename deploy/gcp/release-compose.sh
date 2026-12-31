# Sourced by release.sh after select_target and acquisition of the release lock.
compose=(docker compose -p tracksync -f deploy/compose.yaml -f deploy/compose.smtp.yaml -f deploy/gcp/compose.yaml)
case "$1" in
    test)
        # Reuse the provisioned credential. Rotating it breaks analysis deduplication.
        SETLISTER_TRACKING_SALT=$(systemd-creds decrypt --with-key=host --name=tracking-salt /opt/tracksync/tracking-salt.cred -) || return 1
        [[ ${#SETLISTER_TRACKING_SALT} -ge 32 ]] || return 1
        export SETLISTER_TRACKING_SALT
        if [[ ! -d "$TRACKSYNC_STATE_DIR/mlflow" ]]; then
            mkdir -m 0700 "$TRACKSYNC_STATE_DIR/mlflow" || return 1
        fi
        compose+=(-f deploy/compose.mlflow.yaml -f deploy/compose.tracking.yaml)
        compose+=(-f deploy/compose.youtube-pot.yaml)
        for name in clews-140 clews-129 clews-127 clews-069; do
            if [[ -d "$TRACKSYNC_STATE_DIR/recognition/$name" ]]; then
                export TRACKSYNC_RECOGNITION_BUNDLE=$name
                compose+=(-f deploy/compose.recognition.yaml)
                break
            fi
        done
        ;;
    production) ;;
    *) return 2 ;;
esac
