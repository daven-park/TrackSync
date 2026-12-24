# 120 태스크 (Planned — 2026-12-24 설계, 같은 날 D1~D7 총괄 확정. T1 준비됨)

이 스펙의 태스크는 T1·T2다. T1은 기존 런처에 `--dev` 모드를 더한다(Dev에서 아직 쓰이지 않음). T2가 Dev 활성화 오버레이로 그 모드를 잇는다.
오버레이를 Compose에 붙이는 일(롤아웃)·롤백·106 C4는 총괄 몫이고 태스크가 아니다.

## 공통

- **시작 조건**: T1 — spec Q1(D1~D7 총괄 확정) **충족(2026-12-24) → T1 준비됨**. T2 — T1 커밋, spec Q2 **답함**(태그는 40자 hex 전체 SHA, 3.1절 변수 무변경). Q3 **답함**(서버 오버레이 충돌 없음) — 롤아웃 전 계약 4절 병합·5절 G1 대체 절차는 총괄.
- 구현은 Codex(codex-relay), 태스크 하나씩. 값·이름·문구·키·순서는 [contract.md](contract.md) 2·3절에서 그대로 복사한다.
- 기준: `485742e` 위 120 설계 커밋과 그 확정 커밋.
- **범위(AGENTS·`scripts/agent_scope.py`)**: 각 태스크의 `테스트:`·`수정 파일:` 줄의 경로만 커밋할 수 있다.
- **수정 파일이 아닌 것**: `src/` 전부, `scripts/` 중 `live_tracking.py` 밖, `deploy/backend.Dockerfile`·`compose.yaml`·`compose.mlflow.yaml`·`Caddyfile`·`README.md`·`frontend.Dockerfile`,
  기존 테스트·도우미(`tests/test_live_tracking_activation.py`·`live_tracking_fixtures.py`·`test_deploy_mlflow_overlay.py`·`test_analysis_hooks_isolation.py` 포함), `pyproject.toml`·`uv.lock`, `docs/`·`specs/README.md`·선행 스펙 문서.
- **116·117 보존(매 GREEN 뒤)**: `pytest --no-cov -q tests/test_live_tracking_activation.py tests/test_analysis_hooks_isolation.py tests/test_tracking_lifespan.py tests/test_deploy_mlflow_overlay.py tests/test_architecture.py`가 고치지 않은 채 통과.
- 테스트는 합성 값만: 가짜 `uvicorn.run`(`Mock`), `monkeypatch` 환경, 저장소 YAML·Dockerfile 읽기. 실제 `.env`·소금·Docker·네트워크·포트·서브프로세스·`time.sleep` 없음. 서버를 띄우지 않는다.
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100%). 설치·sync 없음. 프론트엔드·E2E는 건드리지 않으므로 실행하지 않는다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | 총괄(contract 4절) |

## 태스크

### T1 런처 Dev 모드 — 이미지 CMD 옵션으로 서빙하고 릴리스 SHA를 요구함
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: integration — tests/test_live_tracking_dev_launcher.py::test_dev_mode_serves_with_the_image_cmd_options, tests/test_live_tracking_dev_launcher.py::test_dev_mode_needs_the_release_sha, tests/test_live_tracking_dev_launcher.py::test_dev_mode_refuses_a_local_host_or_port, tests/test_live_tracking_dev_launcher.py::test_dev_mode_keeps_the_configuration_check, tests/test_live_tracking_dev_launcher.py::test_local_mode_accepts_an_explicit_host_and_port
- 수정 파일: scripts/live_tracking.py, tests/test_live_tracking_dev_launcher.py
- 메모: contract 2절. `live_tracking.py`는 2.1절 원문으로 통째로 바꾼다(docstring 포함). RED: `--dev` 없음 → argparse 종료 코드 2·`uvicorn.run` 미호출로 첫·셋째 테스트 실패(로그 보관).
  2.2절 상수 `IMAGE_CMD`·`DEV_SERVE`는 새 테스트 파일 상단에 둔다. Dockerfile은 읽기만(`CMD ` 접두 줄 하나를 찾아 `json.loads`).
  픽스처는 새 파일 안에 116 활성화 테스트와 같은 모양으로 둔다(autouse `f.isolated_pipeline`, `launcher`). 기존 116 런처 테스트 둘이 고치지 않은 채 통과해야 한다(로컬 기본값 무변경의 증거).
  `src/` 무수정 — `install_live_tracking`·`load_tracking_config`·`api/main.py` 그대로. 116 Q3 구조 단언(`live_tracking` importer는 `scripts/live_tracking.py` 하나)이 그대로 참.
- 커밋: `feat(tracking): add a Dev mode to the live tracking launcher that keeps the image server options`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 Dev 활성화 오버레이 — 마운트한 런처를 Dev 모드로, 117 MLflow로 기록
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_deploy_tracking_overlay.py::test_overlay_only_adds_the_backend_launch, tests/test_deploy_tracking_overlay.py::test_backend_runs_the_mounted_launcher_in_dev_mode, tests/test_deploy_tracking_overlay.py::test_tracking_environment_reaches_the_dev_mlflow, tests/test_deploy_tracking_overlay.py::test_overlay_secrets_come_only_from_the_runtime, tests/test_deploy_tracking_overlay.py::test_substituted_environment_is_a_valid_dev_configuration
- 수정 파일: deploy/compose.tracking.yaml, tests/test_deploy_tracking_overlay.py
- 메모: contract 3절. 오버레이는 3.1절 원문 바이트 그대로(주석 포함). RED: 파일 없음 → `FileNotFoundError`(로그 보관). `yaml.safe_load` 정적 검사(117 D5와 같음, 의존성 변경 없음).
  `load_tracking_config` 확인은 합성 매핑만 넘긴다(`os.environ` 읽기·쓰기 없음). `compose.yaml`·`compose.mlflow.yaml`은 읽기만.
  Q2 답이 "태그가 hex 커밋이 아님"이면 시작하지 말고 멈춘다(설계가 3.1절 변수를 바꾼 뒤 재개).
- 커밋: `feat(deploy): add a Dev overlay that turns on live MLflow tracking through the launcher`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
