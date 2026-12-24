# 120 태스크 (Planned — 2026-12-24 설계, 같은 날 D1~D7 총괄 확정. T1 완료(`f226535` Claude 독립 검토 통과), T2 완료(`d69fbb7` Claude 독립 검토 통과) → spec-verify·AC-4(총괄) 차례)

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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`f226535`. Claude 독립 검토 **통과(결함 0건)**: 집중 실행 한 번 14 passed(`--no-cov`, 3.20초 — `test_live_tracking_dev_launcher.py` 6건·`test_live_tracking_activation.py` 8건), 변경 두 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 419ae6a..f226535` rc=0, 커밋 변경 파일 2개(태스크 `수정 파일` 그대로, `+142 −4`), 트레일러 `Task: 120-T1`·`Co-Authored-By: Codex`. RED(argparse `unrecognized arguments: --dev`, 5 failed·1 passed — 로컬 회귀 고정 테스트만 통과) → GREEN 6 passed → 116·117 보존 5파일 38 passed → 전체 VERIFY `ruff check`·`ruff format --check`(897 files)·`mypy`(120 files)·`pytest -q` 2821 passed·5 skipped·13 deselected·100%(TOTAL 8568문·1918분기, `scripts/`는 측정 대상 밖이라 수치 무관)·커밋 훅(format·check·mypy·pytest·agent scope) 통과는 Codex 원문 로그(`.agent-reports/120-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: **계약 2.1** — `scripts/live_tracking.py`가 계약 코드 블록과 바이트 동일(`diff` 출력 없음, docstring 포함). 새 상수·함수·모듈·`Any`·`# type: ignore` 없음, `src/` 무수정. **계약 2.2·AC-1** — 테스트 `IMAGE_CMD`·`DEV_SERVE`가 표 그대로이고, `deploy/backend.Dockerfile:41`의 `CMD ` 줄 하나를 `json.loads`해 `IMAGE_CMD`와 `==`로 묶는다(CMD가 바뀌면 깨짐). Dev `uvicorn.run(app, host="0.0.0.0", port=8000, workers=1, root_path="/api", proxy_headers=True, forwarded_allow_ips="*", access_log=False)` — 일곱 옵션 한 쌍씩 대응, `serve` 부작용 안에서 `ANALYSIS_HOOKS`가 `AnalysisHooks`(설치 뒤 서빙). **기본 동작** — `--host`·`--port` 기본값을 `None`으로 옮기고 로컬 분기에서 `127.0.0.1`·`8000`으로 채우므로 116 `test_launcher_installs_before_serving`의 `assert_called_once_with(main.app, host="127.0.0.1", port=8000, workers=1)`가 무수정 통과(`test_live_tracking_activation.py` diff 없음). 로컬 명시값은 `host="0.0.0.0", port=9000, workers=1` 그대로 전달. 오버레이를 붙이지 않으면 이 런처는 Dev에서 쓰이지 않는다(T2 전). **SHA 처리·AC-2** — 거절 둘(모드 충돌 → SHA 없음 순)은 `import uvicorn`·훅 설치 앞이라 `run` 미호출·훅 `None`, 종료 코드 2·계약 문구 그대로. SHA 필수 검사는 진리값(`os.environ.get(...)`)이라 빈 문자열도 거절, 형식은 `load_tracking_config`(`[0-9a-f]{7,40}`, `config.py:84-86`)에 맡김 — `NOT-HEX` → 116 문구로 거절. 40자 전체 SHA(Q2)는 이 정규식 안. 로컬 모드에서는 SHA가 여전히 선택값(116 R10 무변경). 116 Q3 구조 단언(`test_hooks_are_registered_only_by_live_tracking_…`) 통과.
  - 관찰(결함 아님): 1) RED에서 거절 테스트 셋은 종료 코드(argparse도 2)가 아니라 stderr 문구 불일치로 실패했다 — 문구 단언이 있어 RED는 유효. 2) 공통 거절 검사를 `assert_refused` 도우미로 묶고 SHA 제거를 `launcher` 픽스처로 옮긴 것은 계약 2.3 표의 단언을 모두 그대로 지킨다. 3) `isolated_pipeline`은 주변 `SETLISTER_TRACKING_EXPERIMENT`·`TIMEOUT` 등을 지우지 않는다 — 116 활성화 테스트와 같은 기존 모양이고 이 태스크 범위 밖. 4) `--help`에서 `--host`·`--port` 기본값 표시가 사라졌다(동작 무관). 5) 이번엔 `.agent-reports/120-T1.patch`가 없어 패치 바이트 비교는 하지 않았고 계약 원문 `diff`로 대신했다. **T1 쪽 남은 차단 없음** — T2 시작 조건(T1 커밋, Q2·Q3 답) 충족.

### T2 Dev 활성화 오버레이 — 마운트한 런처를 Dev 모드로, 117 MLflow로 기록
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_deploy_tracking_overlay.py::test_overlay_only_adds_the_backend_launch, tests/test_deploy_tracking_overlay.py::test_backend_runs_the_mounted_launcher_in_dev_mode, tests/test_deploy_tracking_overlay.py::test_tracking_environment_reaches_the_dev_mlflow, tests/test_deploy_tracking_overlay.py::test_overlay_secrets_come_only_from_the_runtime, tests/test_deploy_tracking_overlay.py::test_substituted_environment_is_a_valid_dev_configuration
- 수정 파일: deploy/compose.tracking.yaml, tests/test_deploy_tracking_overlay.py
- 메모: contract 3절. 오버레이는 3.1절 원문 바이트 그대로(주석 포함). RED: 파일 없음 → `FileNotFoundError`(로그 보관). `yaml.safe_load` 정적 검사(117 D5와 같음, 의존성 변경 없음).
  `load_tracking_config` 확인은 합성 매핑만 넘긴다(`os.environ` 읽기·쓰기 없음). `compose.yaml`·`compose.mlflow.yaml`은 읽기만.
  Q2 답이 "태그가 hex 커밋이 아님"이면 시작하지 말고 멈춘다(설계가 3.1절 변수를 바꾼 뒤 재개).
- 커밋: `feat(deploy): add a Dev overlay that turns on live MLflow tracking through the launcher`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`d69fbb7`. Claude 독립 검토 **통과(결함 0건)**: 집중 실행 한 번 14 passed(`--no-cov`, 0.41초 — `test_deploy_tracking_overlay.py` 5건·`test_deploy_mlflow_overlay.py` 9건), 변경 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 9b2011c..d69fbb7` rc=0, 커밋 변경 파일 2개(태스크 `수정 파일` 그대로, `+134 −0`), 트레일러 `Task: 120-T2`·`Co-Authored-By: Codex`. RED(`FileNotFoundError`, 5 failed) → GREEN 5 passed → 116·117 보존 5파일(첫 실행 1 failed·37 passed, 무변경 재실행 38 passed — 아래 관찰 1) → 전체 VERIFY `ruff check`·`ruff format --check`(898 files)·`mypy`(120 files)·`pytest -q` 2826 passed·5 skipped·13 deselected·100%(TOTAL 8568문·1918분기, T1과 같음 — YAML·테스트만 추가)·커밋 훅(format·check·mypy·pytest·agent scope) 통과는 Codex 원문 로그(`.agent-reports/120-T2-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: **계약 3.1** — `deploy/compose.tracking.yaml`이 계약 YAML 블록과 바이트 동일(`diff` 출력 없음, 주석 세 줄 포함, ASCII). **R4·R5** — 최상위 `{services}`, 서비스 `{backend}`, 키 정확히 `{command, environment, volumes}`(집합 `==`라 `ports`·`expose`·`network_mode`·`depends_on` 등 모두 배제). 기준 `compose.yaml` `backend`에 `command` 없음 단언 → 오버레이를 빼면 이미지 CMD(R9). **R7 런처 마운트** — 볼륨 정확히 하나(`== [VOLUME]`, `read_only: true`·`create_host_path: false`), target == `command[1]`(`/opt/tracksync/live_tracking.py`), source `deploy/../scripts/live_tracking.py`가 저장소 런처로 해석되고 파일 존재. target은 기준 `/srv/tracksync`와 같지도 그 아래도 아님(`PurePosixPath.is_relative_to` — 같음·하위 둘 다 거름, Windows 경로 해석 회피). 기준 볼륨이 target 하나뿐이라 Compose 병합 시 기존 마운트 보존. **R4·R6 환경** — 네 키 `==` 고정, URI `netloc` `mlflow:5000`이 `compose.mlflow.yaml:21` `--allowed-hosts=` 목록에 있고 `hostname` `mlflow`가 그 파일 서비스 이름. 기준 `backend.environment`(10키)와 겹침 없음. `depends_on` 없음은 키 집합 단언이 보장. **R8 비밀** — 원문 `${…}` 치환이 정확히 두 개·순서대로(`:?` 필수), outbox 경로·타임아웃 변수 없음, 소금 값은 치환식 그대로. **AC-3 설정** — 치환식을 합성 값(`"s"*32`, `abc1234`)으로 바꾼 매핑을 `load_tracking_config`에 직접 넘김(`os.environ` 무접촉) → `uri`·`experiment`·`git_sha`·`salt == b"s"*32`. 계약 3.2 표의 다섯 테스트 이름·단언이 모두 그대로 있다. `subprocess`·네트워크·`.env`·Docker 없음. `src/`·`scripts/`·기준 YAML·Dockerfile 무수정.
  - 관찰(결함 아님): 1) 116·117 보존 첫 실행에서 `test_live_tracking_activation.py::test_activated_app_uploads_a_fresh_analysis_end_to_end`가 `fake.completed.wait(5)` 시간 초과(`OutboxError` 경고)로 1회 실패, 무변경 재실행 통과 — T2는 YAML·정적 테스트만 더해 그 경로(`src/`·런처)에 닿지 않으므로 기존 시간 의존 불안정으로 본다. 원인 미확정이라 별도 추적 후보(이 태스크 범위 밖). 2) `TypedDict`(`Volume`·`Service`·`Compose`)로 `yaml.safe_load` 결과에 타입을 붙여 `Any` 없이 mypy 통과 — 117 테스트 방식과 같은 결. 3) 셋째 테스트의 `hostname in services`·`netloc in hosts`는 계약 "URI의 `host:port`가 허용 목록에, 서비스 이름이 `services`에"를 그대로 나눈 것. 4) 이번에도 `.agent-reports/120-T2.patch`가 없어 계약 원문 `diff`로 대신했다. **T2 쪽 남은 차단 없음** — AC-1~AC-3 코드 몫 완료, spec-verify 가능. AC-4(계약 4절 오프라인 병합)·롤아웃 G1~G8은 총괄.
