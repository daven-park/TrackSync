#!/usr/bin/env bash
# Seoul, 730 hours, e2-standard-4, one IPv4, 40 + 60 GiB pd-balanced.
# Argument: disk USD/GiB-month planning allowance. Excludes traffic, snapshots and tax.
set -eu
export LC_ALL=C
disk_rate=${1-0.15}
[[ "$disk_rate" =~ ^[0-9]+([.][0-9]+)?$ ]] || exit 2
awk -v disk="$disk_rate" 'BEGIN { printf "USD %.2f\n", 730 * (0.172 + 0.005) + 100 * disk }'
