#!/usr/bin/env bash
set -euo pipefail
device=/dev/disk/by-id/google-tracksync-state
root=/srv/tracksync-state
udevadm settle
[[ -b "$device" ]] || exit 1
# Never autoformat a disk with a signature or an unreadable partition table.
blkid -p "$device" >/dev/null || {
    [[ $? == 2 ]] || exit 1
    signatures=$(wipefs --noheadings --output TYPE "$device")
    [[ -z "$signatures" ]] || exit 1
    mkfs.ext4 -m 1 "$device"
}
[[ $(blkid -s TYPE -o value "$device") == ext4 ]] || exit 1
mkdir -p "$root"
entry="UUID=$(blkid -s UUID -o value "$device") $root ext4 defaults,nofail 0 2"
grep -Fqx "$entry" /etc/fstab || echo "$entry" >> /etc/fstab
mountpoint -q "$root" || mount "$root"
[[ $(findmnt -n -o UUID -T "$root") == "$(blkid -s UUID -o value "$device")" ]] || exit 1
install -d -m 0750 -o 10001 -g 10001 "$root/app" "$root/app/tmp"
install -d -m 0700 "$root/tls" /opt/tracksync/models /opt/tracksync/releases
if ! docker compose version >/dev/null 2>&1; then
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose-v2 sqlite3
fi
mkdir -p /etc/systemd/system/docker.service.d
printf '[Unit]\nRequiresMountsFor=%s\nConditionPathIsMountPoint=%s\n' "$root" "$root" > /etc/systemd/system/docker.service.d/state.conf
systemctl daemon-reload
systemctl enable --now docker
