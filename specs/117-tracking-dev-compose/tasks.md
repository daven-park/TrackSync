# 117 태스크 (Done — T1 완료, 2026-12-24 spec-verify 통과)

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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`b8a8116`. Claude 독립 검토 **통과(결함 0건)**: `test_deploy_mlflow_overlay.py` 9 passed(`--no-cov`, 0.27초, 가장 긴 테스트 0.01초), `ruff check deploy tests/test_deploy_mlflow_overlay.py`·`ruff format --check` 통과, `agent_scope.py --range 5515bd4..b8a8116` rc=0, 커밋 변경 파일 2개(태스크 `수정 파일` 그대로, 둘 다 새 파일, 색인 LF), 트레일러 `Task: 117-T1`·`Co-Authored-By: Codex`. RED(9개 모두 `FileNotFoundError: …deploy\compose.mlflow.yaml`) → GREEN 9 passed → 전체 VERIFY 2744 passed·2 skipped·13 deselected·100%(TOTAL 8409문·1884분기 — 116 T2와 같음, 통과 수 +9)·mypy 119 files·ruff·format 860 files·훅 5개 통과는 Codex 원문 로그(`.agent-reports/117-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다. Docker·V1·V2는 실행하지 않았다(총괄 몫))
  - 검토 확인: 계약 2절 — 계약 코드 블록을 뽑아 `deploy/compose.mlflow.yaml`과 `diff`한 결과 **바이트 동일**(주석 두 줄·끝 줄바꿈 포함). 이미지 `ghcr.io/mlflow/mlflow:v3.18.2@sha256:fd627a926b12cc242fa12617b5709dfe3b272a842b85ede1d7117a3edd4ee5e7`(인덱스 digest, D2). 명령 10개 항목이 계약 순서 그대로 — `--host=0.0.0.0`(컨테이너 안)·`--port=5000`·`--workers=1`·SQLite `/mlflow/mlflow.db`·`--artifacts-destination=/mlflow/artifacts`·`--serve-artifacts`·허용 Host 넷(`mlflow:5000`·`127.0.0.1:5000`·`localhost:15000`·`127.0.0.1:15000`)·CORS Origin 둘(`http://localhost:15000`·`http://127.0.0.1:15000`), `*`·`TRACKSYNC_HOST`·공개 호스트 없음(R4·D3). 포트 `127.0.0.1:15000:5000` 하나(R5), 바인드 하나 `${TRACKSYNC_STATE_DIR:?…}/mlflow`→`/mlflow`·`create_host_path: false`로 기준 `…/app`·`…/tls`와 다름(R6). `mem_limit: 1g`·`cpus: 1.0`·`pids_limit: 256`·healthcheck `127.0.0.1:5000/version` 15s/5s/8/30s·`unless-stopped`·`x-logging` json-file 10m×3이 기준 `compose.yaml` 값과 같음(R7·D4). 환경은 `MLFLOW_DISABLE_TELEMETRY: "true"` 하나, 치환은 `TRACKSYNC_STATE_DIR` 하나, `SETLISTER_`·`backend:`·`depends_on` 없음 — 오버레이를 붙여도 기록이 켜지거나 비밀이 요구되지 않는다(R1·R8·D1). 3절 — 상수 다섯 이름·값이 표 그대로(`COMMAND`는 `ALLOWED_HOSTS`·`CORS_ORIGINS`를 `join`해 만들지만 결과 문자열은 2절과 같음), 아홉 테스트 이름·단언이 표 그대로이고 교차 일치(호스트 포트 15000 ↔ Host·Origin, 컨테이너 포트 ↔ `--port`·`mlflow:5000`·`127.0.0.1:5000`, healthcheck Host ↔ 허용 Host, 저장 경로 ↔ 마운트 target)를 값 비교로 고정. `pytestmark = pytest.mark.unit`, `ROOT = …parents[1]`·`read_text(encoding="utf-8")`·`yaml.safe_load`만 사용, import는 `re`·`pathlib`·`typing`·`urllib.parse`·`pytest`·`yaml`뿐(`setlister`·`subprocess`·`os`·네트워크·`.env` 없음). 백엔드 영향 없음 — `5515bd4..HEAD`에서 `deploy/compose.yaml`·`Caddyfile`·`src/`·`scripts/`·`pyproject.toml`·`uv.lock` 변경 0, `pyyaml` 6.0.3은 기존 락(전이 의존성) 그대로 import됨(D5).
  - 관찰(결함 아님): 1) `urllib.parse.urlsplit`은 Origin 문자열 파싱만 하고 네트워크를 쓰지 않는다. 2) mypy가 `packages = ["setlister"]`라 테스트 파일의 `TypedDict`·`cast`는 타입 검사 대상이 아니고 문서 역할이다 — YAML 모양이 바뀌면 단언 실패 대신 `KeyError`로 실패할 수 있으나 어느 쪽이든 RED다. 3) 허용 Host의 호스트 부분을 `split(":")[0]`로 뽑으므로 IPv6 리터럴(`[::1]:…`)이면 오판한다 — 현재 목록에 없고 넣으면 테스트가 실패하므로(목록 동등 단언) 안전한 쪽이다. 4) 전체 digest는 117 spec·contract와만 대조했다 — 저장소의 106 contract에는 앞 8자리(`fd627a92`)만 있고 Y1 원문(`Y1-local.md`)은 저장소 밖이라, 64자 전체 일치는 V2(또는 V1 `config` 출력)에서 총괄이 Y1 원문과 다시 맞춰 보길 권한다. 5) `scripts/agent_scope.py --help`는 인자 처리에서 트레이스백을 내지만(기존 동작, 117 무관) `--range`는 정상(rc=0). 6) 훅 로그의 LF→CRLF 경고는 작업 사본 경고일 뿐 색인은 LF로 무해. **남은 것: 계약 4절 V1(오프라인 병합 `docker compose config`)·5절 V2(런타임 V2-1~V2-7) — 총괄 확인. T1 쪽 남은 차단 없음.**
