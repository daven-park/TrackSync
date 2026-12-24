# 121 태스크 (Done — 2026-12-24 T1 `d42ae57` 검토 통과, spec-verify 통과)

이 스펙의 태스크는 T1 하나다. 오버레이 한 줄과 기존 테스트 단언 한 줄만 바꾼다. Dev 배포·Docker 실행은 없다.

## 공통

- **시작 조건**: spec 미결 사항 없음 — **충족(2026-12-24) → T1 준비됨**.
- 구현은 Codex(codex-relay). 값·키·순서는 [contract.md](contract.md) 2·3절에서 그대로 복사한다.
- 기준: `e9213e9` 위 121 설계 커밋.
- **범위(AGENTS·`scripts/agent_scope.py`)**: 아래 `테스트:`·`수정 파일:` 줄의 경로만 커밋할 수 있다.
- **수정 파일이 아닌 것**: `deploy/compose.yaml`·`compose.tracking.yaml`·`Caddyfile`·`*.Dockerfile`·`README.md`, `src/`·`scripts/`, 다른 테스트(`tests/test_deploy_tracking_overlay.py` 포함)·`tests/conftest.py`, `pyproject.toml`·`uv.lock`, `docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **금지**: Docker·`docker compose` 실행, GCP·네트워크·포트, `.env`·비밀 읽기·생성, 설치·`uv sync`, push, 프론트엔드 테스트·E2E.
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100% — `setlister` 코드 변경이 없으므로 수치 그대로). 커밋 훅 통과(`--no-verify` 금지).
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T1 |

## 태스크

### T1 Dev MLflow 오버레이가 서버 작업 실행을 끈다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_deploy_mlflow_overlay.py::test_overlay_carries_no_secrets_or_tracking_activation
- 수정 파일: deploy/compose.mlflow.yaml, tests/test_deploy_mlflow_overlay.py
- 메모: contract 3절 단언을 먼저 바꾸고 `pytest --no-cov -q tests/test_deploy_mlflow_overlay.py::test_overlay_carries_no_secrets_or_tracking_activation`로 RED(`AssertionError`, `MLFLOW_SERVER_ENABLE_JOB_EXECUTION` 누락)를 확인·보관한다.
  GREEN: contract 2절 한 줄 추가. 값은 따옴표 문자열 `"false"`(YAML `false` 불리언 아님). `mem_limit: 1g`과 다른 모든 줄은 그대로.
  GREEN 뒤 `pytest --no-cov -q tests/test_deploy_mlflow_overlay.py tests/test_deploy_tracking_overlay.py`가 고치지 않은 다른 테스트 포함 모두 통과. 이어서 공통의 백엔드 VERIFY. 두 파일은 한 커밋.
- 커밋: `fix(deploy): turn off MLflow server job execution in the Dev overlay to stay within 1 GiB`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT `d42ae57`
- 검토(Claude, 2026-12-24): **통과.** 두 파일만, contract 2·3절과 글자 그대로. RED 로그는 키 누락 `AssertionError` 하나, GREEN 두 오버레이 파일 14 passed, VERIFY ruff·format 914·mypy 123·pytest 2891 passed·100%, 훅 agent scope 포함 Passed, 트레일러 `Task: 121-T1`. 로그는 커밋 전 작성. 지적 없음.
