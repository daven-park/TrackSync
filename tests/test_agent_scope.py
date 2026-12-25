from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

TASKS = """# 099 태스크

### T1 동작 하나
- 담당: Codex
- 테스트: unit — tests/test_x.py::test_y
  (이어지는 줄) frontend/src/app/x/page.test.tsx
- 수정 파일: src/setlister/x.py, frontend/package.json, DESIGN.md, docs/ui.md, specs/099-thing/spec.md
- 커밋: feat(x): add x

### T2 문서 사본
- 담당: Claude
- 수정 파일: docs/design/tokens-light.md
"""
CODEX = "feat(x): add x\n\nTask: 099-T1\nCo-Authored-By: Codex <noreply@openai.com>\n"


@pytest.fixture
def scope(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import agent_scope

    return agent_scope


@pytest.fixture
def root(tmp_path: Path) -> Path:
    spec = tmp_path / "specs" / "099-thing"
    spec.mkdir(parents=True)
    (spec / "tasks.md").write_text(TASKS, encoding="utf-8")
    return tmp_path


def test_listed_files_pass_and_others_fail(scope, root: Path) -> None:
    ok = [
        "DESIGN.md",
        "docs/ui.md",
        "specs/099-thing/spec.md",
        "tests/test_x.py",
        "src/setlister/x.py",
        "frontend/pnpm-lock.yaml",
        "frontend/src/app/x/page.test.tsx",
    ]
    assert scope.problems(CODEX, ok, root) == []
    found = scope.problems(CODEX, ["src/setlister/other.py", "specs/099-thing/tasks.md", "README.md"], root)
    assert len(found) == 3


def test_rejects_codex_commit_without_its_own_task(scope, root: Path) -> None:
    assert scope.problems("x\n\nCo-Authored-By: Codex <noreply@openai.com>\n", ["src/setlister/x.py"], root)
    claude_task = CODEX.replace("099-T1", "099-T2")
    assert scope.problems(claude_task, ["docs/design/tokens-light.md"], root)
    assert scope.problems(CODEX.replace("099-T1", "099-T9"), ["src/setlister/x.py"], root)


def test_ignores_commits_that_are_not_codex(scope, root: Path) -> None:
    claude = "docs(spec): plan\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
    assert scope.problems(claude, ["specs/099-thing/tasks.md"], root) == []
