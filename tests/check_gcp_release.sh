#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for f in deploy/gcp/{bootstrap,release,target,duckdns,readiness}.sh; do bash -n "$f"; done
terraform -chdir=deploy/gcp fmt -check
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp deploy/gcp/{main.tf,bootstrap.sh} "$tmp/"
terraform -chdir="$tmp" init -backend=false -input=false -no-color >/dev/null
terraform -chdir="$tmp" validate -no-color
ruby -ryaml -e '
doc = YAML.load_file(".github/workflows/release.yml")
trigger = doc["on"] || doc.fetch(true)
input = trigger.fetch("workflow_dispatch").fetch("inputs").fetch("target")
abort unless input.fetch("default") == "test" && input.fetch("options") == %w[test production]
deploy = doc.fetch("jobs").fetch("deploy")
abort unless deploy.fetch("environment") == %q(${{ inputs.target }})
script = deploy.fetch("steps").last.fetch("run")
abort unless script.index("check_target_dns") < script.index("gcloud compute ssh")
'
for workspace in default test; do
    if [[ "$workspace" == default ]]; then
        expected='tracksync-prod,production,tracksync-release,tracksyncReleaseLookup,e2-micro,Asia/Seoul,0 9 * * *,0 18 * * *'
    else
        expected='tracksync-test,test,tracksync-test-release,tracksyncTestReleaseLookup,e2-custom-4-8192,manual'
    fi
    TF_WORKSPACE="$workspace" terraform -chdir="$tmp" console -no-color <<<'join(",", [local.name,local.environment,local.release_id,local.role_id,local.machine_type,!local.schedule_enabled ? "manual" : join(",", [local.hours.zone,local.hours.start,local.hours.stop])])' | grep -Fx "\"$expected\""
done
export COMPOSE_DISABLE_ENV_FILE=1 TRACKSYNC_HOST=tracksync.example.test
export TRACKSYNC_MODEL_DIR=/tmp/model TRACKSYNC_STATE_DIR=/tmp/state
export SETLISTER_JWT_SECRET=fixture SETLISTER_SESSION_SECRET=fixture
export SETLISTER_SMTP_HOST=smtp.example.test SETLISTER_MAIL_FROM=user@example.test
export SETLISTER_SMTP_USER=test SETLISTER_SMTP_PASSWORD=test
docker compose -f deploy/compose.yaml -f deploy/compose.smtp.yaml -f deploy/gcp/compose.yaml config --format json | python3 -c '
import json,sys
services=json.load(sys.stdin)["services"]
proxy=services["proxy"]
assert {(p.get("host_ip"),p["published"]) for p in proxy["ports"]}=={("0.0.0.0","443"),("0.0.0.0","80")}
assert [v["source"].endswith("/gcp/Caddyfile") for v in proxy["volumes"] if v["target"]=="/etc/caddy/Caddyfile"]==[True]
assert all(not services[k].get("ports") for k in ("frontend","backend"))
assert services["backend"]["environment"]["SETLISTER_SMTP_STARTTLS"]=="1"
'
docker run --rm -i --network none -e TRACKSYNC_HOST=tracksync.example.test caddy@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0 caddy validate --adapter caddyfile --config - < deploy/gcp/Caddyfile
docker run --rm -i --network none rhysd/actionlint@sha256:887a259a5a534f3c4f36cb02dca341673c6089431057242cdc931e9f133147e9 - < .github/workflows/release.yml
