#!/usr/bin/env bash
# Hand ONE task of a spec to Codex in this checkout (.claude/skills/codex-relay). Claude runs it.
#
#   scripts/codex_task.sh <NNN> <T<n>> [--note "task-specific hint"]   hand over a task
#   scripts/codex_task.sh <NNN> <T<n>> --fix "what to change"          send review feedback for the same task
#
# Reuses the Codex terminal saved in .agent-reports/codex-terminal (one Codex session per checkout keeps its context
# across tasks); launches one when there is none. Rules live in AGENTS.md, so the prompt stays a few lines.
# Prerequisite: the user ran `scripts/codex_setup.sh` once in this checkout.
set -euo pipefail

NNN=${1:?usage: scripts/codex_task.sh <NNN> <Tn> [--note ...|--fix ...]}
TASK=${2:?usage: scripts/codex_task.sh <NNN> <Tn> [--note ...|--fix ...]}
shift 2
NOTE="" FIX=""
while [ $# -gt 0 ]; do
  case $1 in
    --note) NOTE=$2; shift 2 ;;
    --fix) FIX=$2; shift 2 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done

ROOT=$(git rev-parse --show-toplevel)
SPEC_DIR=$(ls -d "$ROOT"/specs/"$NNN"-*/ 2>/dev/null | head -1)
[ -n "$SPEC_DIR" ] || { echo "no specs/$NNN-* directory" >&2; exit 1; }
SPEC=specs/$(basename "$SPEC_DIR")
ID=$NNN-$TASK
grep -q "^### $TASK\b" "$SPEC/tasks.md" || { echo "$SPEC/tasks.md has no $TASK" >&2; exit 1; }
git -C "$ROOT" diff --quiet && git -C "$ROOT" diff --cached --quiet || { echo "commit or drop local changes first: Codex starts from a clean tree" >&2; exit 1; }
MODEL=${CODEX_MODEL:-gpt-6.1-sol}
EFFORT=${CODEX_EFFORT:-medium}
STATE=$ROOT/.agent-reports/codex-terminal
REPORT=.agent-reports/${ID}.md
mkdir -p "$ROOT/.agent-reports"
rm -f "$ROOT/${REPORT}"

if [ -n "$FIX" ]; then
  PROMPT="[언어 규칙] 모든 응답·진행 안내·보고서는 반드시 한국어로만 쓴다(코드·명령·경로·커밋 메시지만 원문). ${ID} 검토 결과 고칠 것: ${FIX} AGENTS.md '구현자 규칙'대로 같은 태스크 안에서 새 커밋으로 고치고(Task: ${ID} 트레일러), ${REPORT}를 다시 쓴 뒤 마지막 줄에 DONE ${ID} 또는 STOPPED ${ID}: <이유>를 출력한다."
else
  PROMPT="[언어 규칙] 모든 응답·진행 안내·보고서는 반드시 한국어로만 쓴다(코드·명령·경로·커밋 메시지만 원문). ${SPEC} 의 태스크 ${TASK} 하나만 구현한다. 먼저 AGENTS.md를 읽고 '구현자 규칙'을 그대로 따른다(다음 태스크로 넘어가지 않음). 끝나면 ${REPORT}에 보고하고 마지막 줄에 DONE ${ID} 또는 STOPPED ${ID}: <이유>를 출력한다."
  [ -n "${NOTE}" ] && PROMPT="$PROMPT 이 태스크만의 참고: ${NOTE}"
fi

HANDLE=$( [ -f "$STATE" ] && cat "$STATE" || true )
if [ -n "$HANDLE" ] && orca terminal read --terminal "$HANDLE" --json >/dev/null 2>&1; then
  orca terminal send --terminal "$HANDLE" --text "$PROMPT" --enter --wait-submit 20 --json >/dev/null
else
  RESULT=$(orca agent launch --agent codex --surface terminal --model "$MODEL" --effort "$EFFORT" \
    --worktree "path:$ROOT" --prompt "$PROMPT" --json)
  # The launch JSON's shape varies across Orca versions: take the newest terminal Orca lists for this checkout.
  HANDLE=$(orca terminal list --json | python3 -c '
import json, sys
root = sys.argv[1]
found = []
def walk(node):
    if isinstance(node, dict):
        if node.get("worktreePath") == root and str(node.get("handle", "")).startswith("term_"):
            found.append(node["handle"])
        for value in node.values():
            walk(value)
    elif isinstance(node, list):
        for value in node:
            walk(value)
walk(json.load(sys.stdin))
print(found[-1] if found else "")' "$ROOT")
  echo "$HANDLE" > "$STATE"
  echo "$RESULT" | grep -q '"not-delivered"' && echo "WARNING: prompt not delivered (Codex update menu?). Answer it: orca terminal send --terminal $HANDLE --text 3 --enter, then rerun this command." >&2
fi
cat <<MSG
task     : ${ID} ($MODEL / $EFFORT / tier $(grep -o '^service_tier *= *"[a-z]*"' "$ROOT/.codex/config.toml" 2>/dev/null | grep -o '[a-z]*"$' | tr -d '"' || echo standard))
handle   : $HANDLE
wait     : orca terminal wait --terminal $HANDLE --for tui-idle --timeout-ms 3600000 --json
screen   : orca terminal read --terminal $HANDLE --screen --json
report   : $ROOT/${REPORT}
MSG
