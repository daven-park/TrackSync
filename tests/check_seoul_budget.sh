#!/usr/bin/env bash
set -euo pipefail
[[ $(bash deploy/gcp/budget.sh) == "USD 144.21" ]] || exit 1
[[ $(bash deploy/gcp/budget.sh 0.10) == "USD 139.21" ]] || exit 1
if bash deploy/gcp/budget.sh invalid; then exit 1; fi
