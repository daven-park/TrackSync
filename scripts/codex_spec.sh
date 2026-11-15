#!/usr/bin/env bash
# Put a spec's SDD work on Codex inside an Orca worktree, with no per-run briefing: the rules live in AGENTS.md.
#
#   scripts/codex_spec.sh <NNN> [--note "spec-specific hint"] [--name <worktree-name>] [--resend <terminal-handle>]
#
# Steps: 1) create the Orca worktree <NNN>-<spec-dir-suffix> from the repo's base branch when it does not exist,
#        2) make sure ~/.codex/config.toml trusts that path and lets Codex run unattended (backup kept once),
#        3) launch Codex (CODEX_MODEL, CODEX_EFFORT; defaults gpt-6.1-sol / high) with a two-line prompt,
#        4) print the terminal handle and the commands to wait for and read the result.
# `--resend <handle>` only re-sends the prompt (for when Codex's "Update available" menu swallowed it: answer the
# menu first with `orca terminal send --text 3` then `orca terminal send --enter`).
set -euo pipefail

NNN=${1:?usage: scripts/codex_spec.sh <NNN> [--note ...] [--name ...] [--resend <handle>]}
shift
NOTE="" NAME="" RESEND=""
while [ $# -gt 0 ]; do
  case $1 in
    --note) NOTE=$2; shift 2 ;;
    --name) NAME=$2; shift 2 ;;
    --resend) RESEND=$2; shift 2 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done

REPO_ROOT=$(git rev-parse --show-toplevel)
SPEC_DIR=$(ls -d "$REPO_ROOT"/specs/"$NNN"-*/ | head -1)
[ -n "$SPEC_DIR" ] || { echo "no specs/$NNN-* directory" >&2; exit 1; }
NAME=${NAME:-$(basename "$SPEC_DIR")}
WORKTREE=/Users/buschanny/orca/workspaces/setlister/$NAME
MODEL=${CODEX_MODEL:-gpt-6.1-sol}
EFFORT=${CODEX_EFFORT:-high}
CONFIG=$HOME/.codex/config.toml

PROMPT="specs/$NNN 진행해줘. 먼저 AGENTS.md를 읽고 그 'SDD 실행' 절을 그대로 따른다. 끝나면 .agent-reports/$NNN.md에 보고하고 마지막 줄에 DONE $NNN을 출력한다."
[ -n "$NOTE" ] && PROMPT="$PROMPT 이 스펙만의 참고: $NOTE"

if [ -n "$RESEND" ]; then
  orca terminal send --terminal "$RESEND" --text "$PROMPT" --enter --wait-submit 20 --json
  exit 0
fi

if [ ! -d "$WORKTREE" ]; then
  orca worktree create --name "$NAME" --no-parent --json >/dev/null
  [ -d "$WORKTREE" ] || { echo "orca did not create $WORKTREE; check 'orca worktree list --json'" >&2; exit 1; }
fi

# Codex's default sandbox blocks the worktree's linked gitdir, /tmp, ~/.cache and localhost, so unattended runs need
# full access. Keep the first backup so `cp ~/.codex/config.toml.pre-codex-spec ~/.codex/config.toml` restores it.
[ -f "$CONFIG.pre-codex-spec" ] || cp "$CONFIG" "$CONFIG.pre-codex-spec"
grep -q '^approval_policy = ' "$CONFIG" || printf 'approval_policy = "never"  # codex_spec.sh\n%s' "$(cat "$CONFIG")" > "$CONFIG"
grep -q '^sandbox_mode = ' "$CONFIG" || printf 'sandbox_mode = "danger-full-access"  # codex_spec.sh\n%s' "$(cat "$CONFIG")" > "$CONFIG"
grep -qF "[projects.\"$WORKTREE\"]" "$CONFIG" || printf '\n[projects."%s"]\ntrust_level = "trusted"\n' "$WORKTREE" >> "$CONFIG"

mkdir -p "$WORKTREE/.agent-reports"
RESULT=$(orca agent launch --agent codex --surface terminal --model "$MODEL" --effort "$EFFORT" \
  --worktree "path:$WORKTREE" --prompt "$PROMPT" --json)
echo "$RESULT"
HANDLE=$(echo "$RESULT" | python3 -c 'import json,sys; r=json.load(sys.stdin)["result"]; print(r.get("launch",{}).get("outcome",{}).get("handle") or r.get("agentTerminalHandle",""))')
cat <<MSG

worktree : $WORKTREE
handle   : $HANDLE
wait     : orca terminal wait --terminal $HANDLE --for tui-idle --timeout-ms 3600000 --json
screen   : orca terminal read --terminal $HANDLE --screen --json
report   : $WORKTREE/.agent-reports/$NNN.md
If the launch JSON says prompt.outcome is not delivered (Codex update menu), answer the menu and run:
  scripts/codex_spec.sh $NNN --resend $HANDLE
MSG
