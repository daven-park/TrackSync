#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export COMPOSE_DISABLE_ENV_FILE=1 TRACKSYNC_HOST=demo.example.test
export TRACKSYNC_MODEL_DIR=/tmp/models TRACKSYNC_STATE_DIR=/tmp/state
export SETLISTER_JWT_SECRET=fixture SETLISTER_SESSION_SECRET=fixture
export SETLISTER_SMTP_HOST=smtp.example.test SETLISTER_MAIL_FROM=sender@example.test
export SETLISTER_SMTP_USER=fixture-user SETLISTER_SMTP_PASSWORD=fixture-password
export SETLISTER_SMTP_STARTTLS=0
unset SETLISTER_SMTP_PORT
base=(docker compose -f deploy/compose.yaml)
mail=("${base[@]}" -f deploy/compose.smtp.yaml)
"${base[@]}" config --quiet
for key in SETLISTER_SMTP_HOST SETLISTER_MAIL_FROM SETLISTER_SMTP_USER SETLISTER_SMTP_PASSWORD; do
    for mode in empty missing; do
        (
            if [[ "$mode" == empty ]]; then export "$key="; else unset "$key"; fi
            if error=$("${mail[@]}" config --quiet 2>&1) || [[ "$error" != *"$key"* ]]; then
                echo "Expected validation error for $mode $key" >&2
                exit 1
            fi
        )
    done
done
for port in '' 2525; do
    export SETLISTER_SMTP_PORT="$port"
    "${mail[@]}" config --format json | python3 -c '
import json, os, sys
services = json.load(sys.stdin)["services"]
expected = {k: os.environ[k] for k in ("SETLISTER_SMTP_HOST", "SETLISTER_MAIL_FROM", "SETLISTER_SMTP_USER", "SETLISTER_SMTP_PASSWORD")}
expected.update(SETLISTER_SMTP_STARTTLS="1", SETLISTER_SMTP_PORT=os.environ["SETLISTER_SMTP_PORT"] or "587")
for name, service in services.items():
    env = service.get("environment", {})
    if name == "backend":
        assert expected.items() <= env.items()
    else:
        assert expected.keys().isdisjoint(env)
assert "backend" in services
'
done
