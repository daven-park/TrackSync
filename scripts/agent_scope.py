#!/usr/bin/env python3
"""Keep a Codex commit inside the one task it was handed (AGENTS.md, .claude/skills/codex-relay).

    scripts/agent_scope.py <commit-msg-file>        commit-msg hook: checks the staged files
    scripts/agent_scope.py --range <base>..<head>   Claude's review: checks every commit in the range

A commit is Codex's when its message carries `Co-Authored-By: Codex`; any other commit passes untouched.
A Codex commit must carry a `Task: <NNN>-T<n>` trailer naming a task whose `담당:` line says Codex in
specs/<NNN>-*/tasks.md, and may only touch paths written on that task's `테스트:` / `수정 파일:` lines
(plus the lockfile next to a listed package.json / pyproject.toml). Docs, specs and the harness itself are
never Codex's to change, whatever a task lists.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODEX_TRAILER = re.compile(r"^Co-Authored-By:\s*Codex\b", re.MULTILINE | re.IGNORECASE)
TASK_TRAILER = re.compile(r"^Task:\s*(\d{3})-T(\d+)\s*$", re.MULTILINE)
PATH_TOKEN = re.compile(r"[\w.\-\[\]]+(?:/[\w.\-\[\]]+)+")
LOCKFILES = {"package.json": "pnpm-lock.yaml", "pyproject.toml": "uv.lock"}
PROTECTED_PREFIXES = ("specs/", "docs/", ".claude/", ".agent-reports/")
PROTECTED_FILES = frozenset(
    {".pre-commit-config.yaml", "scripts/agent_scope.py", "scripts/codex_task.sh", "scripts/codex_setup.sh"}
)


def is_protected(path: str) -> bool:
    return path.endswith(".md") or path.startswith(PROTECTED_PREFIXES) or path in PROTECTED_FILES


def task_section(tasks_md: str, number: int) -> str | None:
    """Body of `### T<number> …` up to the next `### ` heading, or None when the task is not there."""
    match = re.search(rf"^### T{number}\b.*?(?=^### |\Z)", tasks_md, re.MULTILINE | re.DOTALL)
    return match.group(0) if match else None


def allowed_paths(section: str) -> set[str]:
    allowed: set[str] = set()
    in_field = False  # an indented line that is not a new "- key:" item continues the field above it
    for line in section.splitlines():
        if re.match(r"^\s*-\s*(테스트|수정 파일)\s*:", line):
            in_field = True
        elif re.match(r"^\s*-\s", line) or not line.startswith((" ", "\t")):
            in_field = False
        if in_field:
            allowed.update(PATH_TOKEN.findall(line))
    for path in list(allowed):
        name = path.rsplit("/", 1)[-1]
        if name in LOCKFILES:
            allowed.add(path[: -len(name)] + LOCKFILES[name])
    return allowed


def problems(message: str, files: list[str], root: Path = ROOT) -> list[str]:
    """Why this commit breaks the implementer rules; empty when it is fine (or not Codex's)."""
    if not CODEX_TRAILER.search(message):
        return []
    trailer = TASK_TRAILER.search(message)
    if trailer is None:
        return ["Codex 커밋에 `Task: <NNN>-T<n>` 트레일러가 없다"]
    spec, number = trailer.group(1), int(trailer.group(2))
    tasks_files = sorted(root.glob(f"specs/{spec}-*/tasks.md"))
    if not tasks_files:
        return [f"specs/{spec}-*/tasks.md가 없다"]
    section = task_section(tasks_files[0].read_text(encoding="utf-8"), number)
    if section is None:
        return [f"{spec} tasks.md에 T{number}가 없다"]
    if not re.search(r"^\s*-\s*담당\s*:\s*Codex\b", section, re.MULTILINE | re.IGNORECASE):
        return [f"{spec}-T{number}는 `담당: Codex` 태스크가 아니다"]
    allowed = allowed_paths(section)
    found = []
    for path in files:
        if is_protected(path):
            found.append(f"{path}: 문서·스펙·하네스는 Codex가 고치지 않는다")
        elif path not in allowed:
            found.append(f"{path}: {spec}-T{number}의 테스트·수정 파일 목록에 없다")
    return found


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--range":
        commits = git("rev-list", "--reverse", argv[1]).split()
        checked = [
            (
                sha,
                problems(
                    git("log", "-1", "--format=%B", sha),
                    git("diff-tree", "--no-commit-id", "--name-only", "-r", sha).split(),
                ),
            )
            for sha in commits
        ]
    elif len(argv) == 1:
        message = Path(argv[0]).read_text(encoding="utf-8")
        checked = [("staged", problems(message, git("diff", "--cached", "--name-only").split()))]
    else:
        print(__doc__, file=sys.stderr)
        return 2
    failed = [(sha, found) for sha, found in checked if found]
    for sha, found in failed:
        print(f"[agent-scope] {sha[:10]}", file=sys.stderr)
        for line in found:
            print(f"  - {line}", file=sys.stderr)
    if failed:
        print(
            "[agent-scope] 맡은 태스크 밖의 변경이다. 되돌리거나 STOPPED로 보고한다 (AGENTS.md).",
            file=sys.stderr,
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
