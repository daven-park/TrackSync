#!/usr/bin/env bash
# One-time setup so Codex can implement tasks in this checkout unattended (.claude/skills/codex-relay).
# The USER runs it (`! scripts/codex_setup.sh`): it loosens Codex's own sandbox, which Claude must not do itself.
#
#   1) installs the git hooks (pre-commit + commit-msg agent-scope guard),
#   2) lets Codex run unattended in ~/.codex/config.toml and trusts this checkout's path (first backup kept:
#      `cp ~/.codex/config.toml.pre-codex-spec ~/.codex/config.toml` restores it).
# Codex's default sandbox blocks the linked worktree gitdir, /tmp, ~/.cache and localhost, which the test pipeline needs.
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel)
CONFIG=$HOME/.codex/config.toml

uv run pre-commit install >/dev/null
echo "hooks    : pre-commit, commit-msg (agent-scope) installed"

[ -f "$CONFIG.pre-codex-spec" ] || cp "$CONFIG" "$CONFIG.pre-codex-spec"
grep -q '^approval_policy = ' "$CONFIG" || printf 'approval_policy = "never"  # codex_setup.sh\n%s' "$(cat "$CONFIG")" > "$CONFIG"
grep -q '^sandbox_mode = ' "$CONFIG" || printf 'sandbox_mode = "danger-full-access"  # codex_setup.sh\n%s' "$(cat "$CONFIG")" > "$CONFIG"
grep -qF "[projects.\"$ROOT\"]" "$CONFIG" || printf '\n[projects."%s"]\ntrust_level = "trusted"\n' "$ROOT" >> "$CONFIG"
mkdir -p "$ROOT/.agent-reports"
echo "codex    : unattended + trusted for $ROOT"
