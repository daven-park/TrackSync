# 117 태스크 (Planned — D1~D6 총괄 확정, T1 시작 가능)

이 스펙의 태스크는 T1 하나다. 파일 하나(`deploy/compose.mlflow.yaml`)와 그 정적 검사 테스트 하나만 만든다. 기록 활성화·백엔드 연결·Dev 배포·Docker 실행은 없다.

## 공통

- **시작 조건**: spec Q1(D1~D6) 총괄 확정 — **충족**(2026-12-24, `373fc0c` 권고 그대로). 116 T3·106 C2·C4와 **무관**하다(켜는 것이 없음).
- 구현은 Codex(codex-relay). 오버레이는 [contract.md](contract.md) 2절을 **문자 그대로** 복사하고, 테스트 단언·상수 이름은 3절 표 그대로 쓴다.
- 기준: 117 설계 커밋 `373fc0c`와 그 위의 확정 커밋(이 문서를 바꾼 커밋).
- **범위(AGENTS·`scripts/agent_scope.py`)**: 아래 `테스트:`·`수정 파일:` 줄의 경로만 커밋할 수 있다.
- **수정 파일이 아닌 것**: `deploy/compose.yaml`·`deploy/Caddyfile`·`deploy/*.Dockerfile`·`deploy/README.md`, `src/`·`scripts/`·기존 테스트·`tests/conftest.py`, `pyproject.toml`·`uv.lock`, `docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **금지**: Docker·`docker compose` 실행, 네트워크, 포트, `.env` 읽기·생성, 실제 데이터, 설치·`uv sync`, 의존성 추가. 테스트는 `subprocess`·`os.environ`·`setlister`를 쓰지 않는다.
- `pyyaml`은 이미 설치돼 있다(`uv.lock`: `uvicorn[standard]`·`pre-commit`의 전이 의존성). `import yaml`이 실패하면 설치하지 말고 멈추고 보고한다.
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100% — `setlister` 코드 변경이 없으므로 수치 그대로여야 한다). 설치·sync 없음.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | 총괄 V1(contract 4절) — 태스크 아님 |

## 태스크

### T1 Dev 오버레이가 고정 이미지·loopback·명시 Host/Origin으로 MLflow만 띄운다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_deploy_mlflow_overlay.py::test_overlay_defines_only_the_mlflow_service, tests/test_deploy_mlflow_overlay.py::test_image_is_pinned_to_the_verified_digest, tests/test_deploy_mlflow_overlay.py::test_server_command_is_exact, tests/test_deploy_mlflow_overlay.py::test_host_and_origin_allowlists_are_private_and_explicit, tests/test_deploy_mlflow_overlay.py::test_port_is_loopback_only_and_matches_the_tunnel, tests/test_deploy_mlflow_overlay.py::test_health_probe_reaches_an_allowed_host, tests/test_deploy_mlflow_overlay.py::test_state_is_one_private_bind_mount, tests/test_deploy_mlflow_overlay.py::test_resources_restart_and_log_rotation, tests/test_deploy_mlflow_overlay.py::test_overlay_carries_no_secrets_or_tracking_activation
- 수정 파일: deploy/compose.mlflow.yaml, tests/test_deploy_mlflow_overlay.py
- 메모: contract 2절(파일 원문)·3절(상수·단언 표). RED: 테스트만 두고 실행해 9개 모두 `FileNotFoundError`(오버레이 없음)를 확인한 뒤 GREEN에서 2절 파일을 추가한다 — 둘은 한 커밋.
  `pytestmark = pytest.mark.unit`. 파일은 `ROOT = Path(__file__).resolve().parents[1]` 기준으로 읽고 `yaml.safe_load`만 쓴다. 기준 `deploy/compose.yaml`은 읽기만 한다.
  VERIFY 뒤 `git diff --stat <base>..HEAD`가 두 파일뿐임을 보고한다(기준 오버레이·공용 파일 무수정의 증거).
- 커밋: `feat(deploy): add the dev-only MLflow compose overlay`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
