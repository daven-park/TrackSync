---
id: "120"
title: Dev 실시간 MLflow 기록 켜기 (116 런처 Dev 모드 + 활성화 오버레이 — 이미지 CMD 옵션 보존, 기본 꺼짐)
status: Done           # 2026-12-24 spec-verify: AC-1~AC-3 통과, AC-4 로컬 오프라인 병합 통과 → In Progress. 같은 날 AC-4 서버 gcp·SMTP 몫 통과(총괄, 6bc4da9 배포 전) → Done. 남은 G-Z6 확인(실제 MLflow 중단·실서비스 롤백·장시간 자원)은 완료 조건 밖
milestone: Post-MVP
domains: [ING]
prd: [FR-15, NFR-04, NFR-10]
depends_on: ["089", "101", "106", "116", "117"]
---

# 120 Dev 실시간 MLflow 기록 켜기 (106 C4·G-Z6 앞 코드 몫)

> 작성 기준: 통합 브랜치 `integration/tracksync`, HEAD `485742e`(119 병합). 사용자가 Dev 배포를 요청했고, 총괄이 설계를 배정했다.
> 정의 출처: 116 spec 관찰 1·D5·"남은 것"(Dev CMD), 117 spec D1·계약 2절(`mlflow` 서비스), 089 2절(URI·실험·소금)·8절(`backend:` 초안),
> 통합 검토 `.agent-reports/dev-compat.md` 5절(런처가 Dev CMD 옵션을 버리면 `auth_limits` 키와 `/api` 경로가 깨짐).
> 실제 파일(읽기만): `deploy/backend.Dockerfile:41`(CMD), `deploy/compose.yaml`(`backend`), `deploy/compose.mlflow.yaml`, `scripts/live_tracking.py`,
> `src/setlister/tracking/config.py`·`lifecycle.py`, `src/setlister/pipeline/live_tracking.py`(`install_live_tracking`), `tests/test_live_tracking_activation.py`.
> **이 스펙은 코드 두 곳만 바꾼다**: 기존 런처에 `--dev` 모드 하나(T1), 새 활성화 오버레이 `deploy/compose.tracking.yaml`과 그 정적 검사(T2).
> Dev에 배포하지 않고, Docker를 실행하지 않으며, 기준 Dockerfile·`compose.yaml`·`compose.mlflow.yaml`·제품 코드(`src/`)를 바꾸지 않는다.

## 배경

116이 실시간 기록을 만들었지만 등록은 `scripts/live_tracking.py` 런처에서만 일어난다(116 D5). Dev 이미지는 런처를 쓰지 않는다 — CMD가 `uvicorn setlister.api.main:app …`를 바로 띄우고, 이미지에는 `scripts/`가 없다(`COPY src`만, 설치 뒤 `/app/src`도 지움).
117은 MLflow 서비스만 Dev에 붙일 수 있게 했고 백엔드는 잇지 않았다(117 D1). 남은 코드 몫은 **Dev 백엔드가 런처로 뜨되, 이미지 CMD가 주던 서버 옵션을 하나도 잃지 않게** 하는 것이다.

### 실제 설정 대조 (읽기만)

1. **Dev CMD 옵션 일곱 개가 서비스 동작이다.** `--host 0.0.0.0 --port 8000 --workers 1 --root-path /api --proxy-headers --forwarded-allow-ips=* --no-access-log`.
   로컬 런처는 `uvicorn.run(app, host="127.0.0.1", port=8000, workers=1)`만 한다. 이대로 Dev에 쓰면 `root_path`가 빠져 `/api` 아래 경로·OAuth 콜백이 어긋나고,
   `proxy_headers`가 빠져 `auth_limits`가 모든 사용자를 Caddy IP 하나로 센다(dev-compat 5절). 접근 로그가 켜지면 쿼리 문자열 등이 로그에 남는다.
2. **신뢰 경계는 Compose 네트워크다.** 기준 `backend`는 포트를 게시하지 않고, 공개 포트는 `proxy`(Caddy)만 갖는다. 그래서 `--forwarded-allow-ips=*`가 안전하다.
   활성화 오버레이가 `backend`에 `ports`·`expose`·`network_mode`를 더하면 이 전제가 깨진다 → 오버레이 키를 셋으로 고정한다(R5).
3. **런처를 이미지에 넣지 않고 마운트할 수 있다.** 런처는 `setlister`를 설치된 가상환경(`/app/.venv`, `PATH` 앞)에서 import하고 `uvicorn`도 거기 있다. 스크립트 파일 하나만 읽기 전용 바인드로 넣으면 된다.
   Compose는 `volumes`를 `target`으로 합치므로 기준 `/srv/tracksync` 마운트는 그대로 남는다. `command`는 대체되고, 오버레이를 빼면 이미지 CMD로 돌아간다.
4. **설정 검증은 이미 있다.** `load_tracking_config`(089 2절)가 URI·실험 접두사·소금 32바이트·타임아웃·`SETLISTER_GIT_SHA` 형식(7~40자 소문자 hex, 없으면 `None`)을 본다.
   `install_live_tracking`은 설정이 틀리면 `False`, 런처는 그때 종료 코드 2(116 D5). 다만 **Git SHA는 선택값**이라 Dev Run이 커밋 없이 남을 수 있다 → Dev 모드에서만 필수로 한다(R2).
5. **MLflow 상태는 시작을 막지 않는다.** `install_live_tracking`은 설정만 읽고 네트워크를 쓰지 않는다. `open_tracking_runtime`은 outbox와 HTTP 클라이언트를 만들 뿐이고, 전송은 `tracking.start()` 뒤 별도 스레드다(101).
   MLflow가 죽어 있으면 행이 outbox에 쌓여 재시도된다. 그러니 오버레이에 `depends_on: mlflow`를 두지 않는 것만 지키면 된다(R6).
6. **outbox 경로는 기본값이 맞다.** `SETLISTER_DATA_ROOT=/srv/tracksync/sources` → 기본 `/srv/tracksync/tracking/outbox.db`(오디오 루트 밖, 기준 바인드 마운트 안, `mkdir` 자동). 명시 경로는 상위 디렉터리를 만들지 않아 오히려 위험하다 → 변수를 두지 않는다(D5).
7. **`TRACKSYNC_RELEASE_TAG`가 이미 릴리스 커밋이다.** `deploy/README.md`는 `TRACKSYNC_RELEASE_TAG="$(git rev-parse --short HEAD)"`로 이미지 태그를 정한다. 같은 변수를 `SETLISTER_GIT_SHA`로 넘기면 Run의 커밋이 이미지와 어긋날 수 없다(D4).
   총괄 확인(Q2): 지금 Dev(`tracksync-test`) frontend·backend 태그는 둘 다 40자 소문자 hex 전체 SHA다. 롤아웃도 후보 커밋의 **전체 40자 SHA**를 쓴다(`load_tracking_config`는 7~40자를 받으므로 코드 무변경).
8. **서버의 다른 오버레이와 겹치지 않아야 한다.** Dev 서버에는 저장소 밖의 gcp(로그 등)·SMTP 오버레이가 있다(서버 쪽 파일, 이 저장소에서 보지 않음). 활성화 오버레이는 `command`·`environment`(새 키 넷)·`volumes`(새 target 하나)만 더하므로,
   그 오버레이들이 `backend.command`나 같은 환경 키를 쓰지 않는 한 그대로 합쳐진다. 확인은 롤아웃 전 총괄의 오프라인 병합(계약 4절)이다.
   총괄 확인(Q3): 서버 `gcp/compose.yaml`·`compose.smtp.yaml`에 `command`도 `SETLISTER_TRACKING_*`·`SETLISTER_GIT_SHA` 키도 없고, 서버 backend Dockerfile CMD는 저장소 CMD와 같다.

## 범위와 완료 조건

T1·T2. 합성 입력만으로 RED → GREEN → VERIFY(백엔드 라인·브랜치 100% — `scripts/`는 커버리지 대상 밖이라 수치는 그대로).
Docker·네트워크·포트·`.env`·실제 소금·실제 데이터·Dev·설치 없음.

바꾸지 않는 것: `deploy/backend.Dockerfile`·`deploy/compose.yaml`·`deploy/compose.mlflow.yaml`·`deploy/Caddyfile`·`deploy/README.md`, `src/` 전부, `scripts/` 중 `live_tracking.py` 밖,
기존 테스트(`tests/test_live_tracking_activation.py` 포함 — 로컬 기본값 단언이 그대로 통과해야 한다), `pyproject.toml`·`uv.lock`, `docs/`·`specs/README.md`·선행 스펙 문서.

## 사용자 스토리

- 운영자로서 Dev에서 `-f deploy/compose.tracking.yaml`을 붙였을 때만 새 분석이 `TrackSync/service-analysis-dev` 실험의 Run으로 남길 원한다.
- 운영자로서 기록을 켜도 `/api` 경로·OAuth·로그인 한도·로그가 지금 Dev와 같길 원한다.
- 운영자로서 MLflow가 죽어 있어도 분석이 되고, 오버레이를 빼고 다시 올리면 지금 Dev와 똑같이 뜨길 원한다.
- 운영자로서 소금·비밀이 저장소·로그·Compose 파일에 남지 않길 원한다.

## 요구사항

- R1 (Dev 모드, T1). `scripts/live_tracking.py --dev`는 훅을 설치한 뒤 `uvicorn.run(app, host="0.0.0.0", port=8000, workers=1, root_path="/api", proxy_headers=True, forwarded_allow_ips="*", access_log=False)`로 띄운다.
  이 인자는 `deploy/backend.Dockerfile` CMD 옵션과 하나하나 대응하고, 테스트가 두 쪽을 함께 고정한다(CMD가 바뀌면 테스트가 깨진다).
- R2 (Dev 필수 설정, T1). `--dev`인데 `SETLISTER_GIT_SHA`가 비어 있으면 설치 전에 종료 코드 2로 거절한다. 형식 검사는 기존 `load_tracking_config`가 한다(틀리면 기존 116 거절). 그 밖의 설정 규칙은 바꾸지 않는다.
- R3 (모드 분리, T1). `--dev`와 `--host`·`--port`를 함께 주면 종료 코드 2. 로컬 모드(`--dev` 없음)는 116 그대로 — 기본 `127.0.0.1:8000`·`workers=1`, `--host`·`--port` 지정 가능.
  거절 경로는 모두 `uvicorn.run`을 부르지 않고 `ANALYSIS_HOOKS`를 설치하지 않는다.
- R4 (활성화 오버레이, T2). `deploy/compose.tracking.yaml`은 `backend`에 계약 3절 원문 그대로 `command`·`environment`·`volumes`만 더한다. 명령은 마운트된 런처의 `--dev`, 환경은
  `SETLISTER_TRACKING_URI=http://mlflow:5000`(117 허용 Host)·`SETLISTER_TRACKING_EXPERIMENT=TrackSync/service-analysis-dev`·`SETLISTER_TRACKING_SALT=${SETLISTER_TRACKING_SALT:?…}`·`SETLISTER_GIT_SHA=${TRACKSYNC_RELEASE_TAG:?…}`.
- R5 (신뢰 경계 보존). 오버레이 최상위는 `services`뿐, 서비스는 `backend`뿐, 그 키는 정확히 `command`·`environment`·`volumes`. `ports`·`expose`·`network_mode`·`networks`·`depends_on`·`healthcheck`·`logging`·`image`·`build`·`env_file`·`restart`가 없다.
- R6 (MLflow 상태와 무관). `depends_on`이 없고(R5), 런처·설치가 네트워크를 쓰지 않는다(관찰 5, 코드 무변경). MLflow가 없어도 백엔드 healthcheck는 기준 그대로다.
- R7 (런처 마운트). 볼륨 하나 — `../scripts/live_tracking.py` → `/opt/tracksync/live_tracking.py`, `read_only: true`, `create_host_path: false`. 기준 `backend` 볼륨과 target이 다르다. 이미지에 파일을 복사하지 않는다.
- R8 (비밀). 오버레이의 `${…}` 치환은 정확히 둘(`SETLISTER_TRACKING_SALT`·`TRACKSYNC_RELEASE_TAG`, 둘 다 `:?` 필수)이고 소금 값 문자열이 없다. 소금은 런타임 환경에서만 온다. `TrackingConfig.salt`는 이미 `repr=False`(코드 무변경).
- R9 (기본 꺼짐·되돌리기). 오버레이를 빼면 `backend`는 기준 그대로(이미지 CMD, `SETLISTER_TRACKING_*` 없음 → 116 R10 꺼짐). 로컬 `uvicorn setlister.api.main:app`도 그대로.

## 수용 기준

- AC-1 (R1 — T1). Given 합성 추적 환경(URI·소금 32바이트·`SETLISTER_GIT_SHA=abc1234`), When `main(["--dev"])`, Then `uvicorn.run`이 훅 설치 뒤 한 번, 위 일곱 키워드로 불린다. 같은 테스트가 `backend.Dockerfile`의 `CMD` JSON이 계약 2.2절 목록과 같음을 단언한다.
- AC-2 (R2, R3 — T1). `--dev` + SHA 없음 → 종료 코드 2·계약 문구·`uvicorn.run` 없음·훅 `None`. `--dev --host …` / `--dev --port …` → 종료 코드 2·문구·`uvicorn.run` 없음·훅 `None`. 로컬 `--host 0.0.0.0 --port 9000` → `uvicorn.run(app, host="0.0.0.0", port=9000, workers=1)`.
  기존 `test_launcher_refuses_to_start_untracked`·`test_launcher_installs_before_serving`가 고치지 않은 채 통과한다.
- AC-3 (R4~R8 — T2). Given 저장소의 `compose.tracking.yaml`·`compose.yaml`·`compose.mlflow.yaml`, When `yaml.safe_load`로 읽으면(Docker 없음), Then 계약 3.2절 표의 단언이 모두 참이다 — 키 집합·명령·환경·볼륨·치환·URI↔117 허용 Host 교차 일치,
  그리고 합성 값으로 치환한 환경을 `load_tracking_config`에 넣으면 URI `http://mlflow:5000`·실험 `TrackSync/service-analysis-dev`·`git_sha` 합성 값이 나온다.
- AC-4 (오프라인 병합, 총괄 — 120 태스크 밖). 계약 4절 절차로 합친 `docker compose config`에서 `backend`만 바뀌고(`command`·환경 넷·볼륨 하나), `frontend`·`proxy`·`mlflow`는 117 V1 결과와 같다. 서버 gcp·SMTP 오버레이를 넣은 순서로도 같다.

## 범위 밖 (총괄)

| 경계 | 내용 |
|---|---|
| 106 C4·G-Z6 | Dev 1 GiB MLflow·백엔드 정상 상태 자원 관측, 운영 outbox 실행 |
| 롤아웃 | 소금 생성·보관(서버 비밀 저장소), 릴리스 체크아웃 확인, `up -d`, 첫 Run 확인, 활성 분석 없음 확인, 백업 |
| 롤백 | 오버레이 빼고 `up -d --no-build` — 계약 5절은 확인 항목만 적는다 |
| `deploy/README.md` 활성화 절 | 공용 문서 — 롤아웃 확인 뒤 총괄 |
| 112 F4 | 재시작 시 열린 Run 닫기(116 D4) |

## 결정 기록 (2026-12-24 총괄 확정 — 제안 그대로)

- D1 진입점: **기존 런처에 `--dev` 플래그 하나.** 대안 (a) 새 Dev 런처 — 등록 경로가 둘이 되어 116 Q3 "importer 하나" 구조 테스트를 바꿔야 함, (b) 런처에 `--root-path` 등 일곱 플래그 — 오버레이 명령이 길어지고 하나 빠뜨리기 쉬움.
- D2 런처 반입: **활성화 오버레이의 읽기 전용 바인드 마운트.** 대안 (a) Dockerfile에 `COPY scripts/live_tracking.py` — 기준 이미지를 바꾸고 기록이 꺼진 배포에도 파일이 들어감, (b) 런처를 `src/` 패키지로 이동 — 116 의존 방향(`api`↔`pipeline`) 재설계.
- D3 설정 실패: **fail-closed(종료 코드 2) 유지.** 필수 값 누락은 Compose `:?`가 기동 전에 막고, 형식 오류만 컨테이너 재시작으로 드러난다. 되돌리기는 오버레이를 빼는 것. 대안: Dev 모드에서 기록 없이 계속 — 켰다고 믿는 상태로 기록이 조용히 빠짐.
- D4 릴리스 SHA: **`SETLISTER_GIT_SHA: ${TRACKSYNC_RELEASE_TAG:?…}`** — 이미지 태그와 같은 값. 태그가 hex가 아니면(`local` 등) `load_tracking_config`가 거절해 런처가 종료 코드 2. 대안: 별도 `TRACKSYNC_GIT_SHA` — 이미지와 어긋날 수 있음.
  **확인됨(Q2)**: Dev 태그는 전체 40자 소문자 hex. 롤아웃은 깨끗한 로컬 후보 체크아웃의 `git rev-parse HEAD`(전체 SHA)를 태그로 쓴다 — 계약 3절 변수는 그대로.
- D5 outbox 경로: **변수 없음(기본 `/srv/tracksync/tracking/outbox.db`).** 대안: 명시 `SETLISTER_TRACKING_OUTBOX_PATH` — 상위 디렉터리를 만들지 않아 첫 기동에 기록이 꺼질 수 있음.
- D6 실험·URI: **오버레이에 둘 다 명시.** 실험 기본값과 같지만 코드 기본값이 바뀌어도 Dev 실험이 움직이지 않게. URI는 117 허용 Host `mlflow:5000`과 테스트로 교차 일치.
- D7 검사: **T1 런처 단위 테스트(가짜 `uvicorn.run`) + T2 `yaml.safe_load` 정적 검사**(117 D5와 같은 방식, 의존성 변경 없음). `docker compose config`(계약 4절)와 Dev 실행은 총괄.

## 미결 사항

| # | 질문 | 누가 | 막는 것 |
|---|---|---|---|
| Q1 | D1~D7 확정 | 총괄 | **답(2026-12-24)**: 제안 그대로 확정. T1 시작 가능 |
| Q2 | D4 — Dev `TRACKSYNC_RELEASE_TAG`가 hex 커밋인지 | 총괄(서버 확인) | **답**: 지금 frontend·backend 태그 모두 40자 소문자 hex(`e7ef372c869599a97135d82b7c49abbf300f2f87`), `deploy/compose.yaml`이 `TRACKSYNC_RELEASE_TAG`를 씀. 후보 전체 SHA 사용. T2 변수 무변경 |
| Q3 | 서버 gcp·SMTP 오버레이가 `backend.command`·`SETLISTER_TRACKING_*`·`SETLISTER_GIT_SHA`를 쓰지 않는지 | 총괄(서버 확인) | **답**: 안 씀(`command`·추적/SHA 키 없음), 서버 backend Dockerfile CMD 일치. 롤아웃 전 계약 4절 오프라인 병합은 그대로 한다 |

### G1 대체 절차 (총괄 확정)

Dev 서버에는 `.git` 없는 릴리스 아카이브만 있어 `git rev-parse` 비교(계약 5절 G1 초안)를 할 수 없다. 대신 계약 5절 G1의 세 확인을 모두 통과해야 롤아웃한다 —
깨끗한 로컬 후보 체크아웃의 전체 SHA를 이미지 태그로, 아카이브의 런처·앱 소스 해시가 후보와 같음, 실행 중 이미지가 그 태그·그 이미지 ID임.
서버 전용 배포 파일(`gcp/compose.yaml`·`compose.smtp.yaml` 등)은 아카이브 교체와 별도로 보존한다(덮어쓰지 않음).

## 검증 기록

**2026-12-24 spec-verify — AC-1~AC-3 통과, AC-4 부분(로컬 오프라인 병합만) → 상태 `In Progress` 유지, Done 아님.** 범위 `419ae6a..9a7e91e`(구현 `f226535`·`d69fbb7`, 각 Claude 독립 검토 통과 `9b2011c`·`9a7e91e`). 백엔드만(UI 없음 — 화면 확인·E2E·프론트엔드 해당 없음).

- **전체 테스트는 다시 돌리지 않음(작업 지시: 중복 전체 실행 금지).** 근거: `d69fbb7..HEAD` 차이는 `tasks.md`뿐이고 코드·YAML·테스트 바이트가 T2 VERIFY 시점과 같다(`deploy/compose.tracking.yaml` blob `1c48fae246eb35b619e15abe09ab9fc939b42ca1`, `d69fbb7`·HEAD 동일). 증거는 Codex T2 원문 로그(작성 16:17~16:21, 커밋 `d69fbb7` 16:21:36 전, 검토 뒤 무변경 — SHA-256 앞 12자: `pytest` `bff03151e99a`·`lint` `a4443afdcfb6`·`format` `f20d245ef750`·`mypy` `15262ab0f45f`·`green` `a135cfeda9d8`·`regression` `edddfc899042`·`regression-retry` `fa962bc1cd99`·`commit` `08171d6ce301`):
  `ruff check .` All checks passed · `ruff format --check .` 898 files already formatted · `mypy` 120 source files no issues · `pytest -q` **2826 passed, 5 skipped, 13 deselected**(169.96초), 커버리지 **100%**(TOTAL 8568문·1918분기, 누락 0 — `scripts/`는 측정 대상 밖, T1·119와 같은 수치) · 커밋 훅(ruff format·ruff check·mypy·pytest·agent scope) Passed. 실행 환경: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·sync·네트워크 없음.
- **간헐 실패 기록**: 116·117 보존 5파일 첫 실행(`120-T2-regression.log`)에서 `test_live_tracking_activation.py::test_activated_app_uploads_a_fresh_analysis_end_to_end`가 `fake.completed.wait(5)` 시간 초과로 1 failed·37 passed(캡처 로그 `WARNING setlister.tracking:sender.py:87 OutboxError`). **아무것도 고치지 않은 채** 재실행(`120-T2-regression-retry.log`) 38 passed, 이어진 전체 `pytest -q`·커밋 훅 pytest도 통과. T2는 YAML·정적 테스트만 더해 그 경로(`src/`·런처)에 닿지 않으므로 기존 시간 의존 불안정으로 본다. 원인 미확정 — 별도 추적 후보(120 범위 밖).

| AC | 테스트(실행 로그에서 이름 확인) | 결과 |
|---|---|---|
| AC-1 | `test_live_tracking_dev_launcher.py::test_dev_mode_serves_with_the_image_cmd_options`(Dockerfile `CMD` JSON == `IMAGE_CMD` 포함) | passed(`120-T1-green.log` -v), 전체 실행 포함 |
| AC-2 | `::test_dev_mode_needs_the_release_sha`, `::test_dev_mode_refuses_a_local_host_or_port[extra0|extra1]`, `::test_dev_mode_keeps_the_configuration_check`, `::test_local_mode_accepts_an_explicit_host_and_port`; 무수정 116 `test_live_tracking_activation.py::test_launcher_refuses_to_start_untracked`·`::test_launcher_installs_before_serving` | 1·2·1·1 passed(`120-T1-green.log`), 116 둘은 보존 5파일 실행 38 passed 안 |
| AC-3 | `test_deploy_tracking_overlay.py::test_overlay_only_adds_the_backend_launch`, `::test_backend_runs_the_mounted_launcher_in_dev_mode`, `::test_tracking_environment_reaches_the_dev_mlflow`, `::test_overlay_secrets_come_only_from_the_runtime`, `::test_substituted_environment_is_a_valid_dev_configuration` | 5 passed(`120-T2-green.log` -v) |
| AC-4 로컬 | 계약 4절 오프라인 `docker compose config`(총괄 실행, `d69fbb7`, overlay blob `1c48fae…`) | **통과**: (b)−(a) 차이는 `backend`의 `command`·환경 네 키·읽기 전용 바인드 하나뿐, `frontend`·`proxy`·`mlflow` 및 그 밖 서비스 차이 없음, `TRACKSYNC_RELEASE_TAG`·소금이 비면 `:?`로 거절 |
| AC-4 서버 | 서버 gcp·SMTP 오버레이를 넣은 순서로 같은 병합 | **미완 — 확인 안 함**(사용자 보류). 120을 Done으로 올리지 않는 이유 |

전체 실행(`pytest -q`) 수 2826 = T1 전체 2821 + T2 새 테스트 5로, 두 태스크의 새 테스트 11개(매개변수 포함 노드 12)가 전체 실행에 들어 있다. 실패·누락 0.

- **계약 대조(이 검증에서 직접)**: 2.1절 코드 블록 ↔ `scripts/live_tracking.py`, 3.1절 YAML 블록 ↔ `deploy/compose.tracking.yaml` 모두 `diff` 출력 없음(바이트 동일). `419ae6a..HEAD`의 `src/`·`pyproject.toml`·`uv.lock`·`docs/`·`deploy/compose.yaml`·`compose.mlflow.yaml`·`backend.Dockerfile`·`tests/test_live_tracking_activation.py`·`specs/README.md` 변경 없음. 2.2·2.3·3.2절 상수·단언은 T1·T2 검토 기록(tasks.md) 그대로. CONTRIBUTING 3.1 — diff 추가 줄에 `Any`·`# type: ignore`·`subprocess`·`time.sleep` 없음, 새 추상화 없음.
- **하지 않은 것**: 전체 테스트 재실행(위 근거), Docker·GCP·네트워크·설치·실제 데이터·`.env`, AC-4 서버 몫, Dev 롤아웃(계약 5절 G1~G8)·106 C4, 프론트엔드·E2E. 공용 문서(`specs/README.md` 현황·"다음 차례")는 작업 지시(공용 문서 수정 금지)에 따라 **갱신하지 않음**.
- **Done 조건(남은 것)**: AC-4 서버 gcp·SMTP 오버레이 포함 오프라인 병합 통과(총괄) → status `Done`·README 반영.

### AC-4 서버 몫 통과와 Dev 롤아웃 (2026-12-24, 총괄 — 위 기록 뒤 추가)

위 기록의 "AC-4 서버 미완" 판정은 그 시점 사실로 둔다. 그 뒤 사용자가 배포 재개를 지시했고, 총괄이 Dev 롤아웃 전에 서버의 gcp·SMTP 오버레이를 넣은 순서로 계약 4절 병합을 합성값으로 확인해 **통과**했다.
그래서 AC-1~AC-4가 모두 충족되어 status를 `Done`으로 올린다. 출처: 총괄 Dev 배포 기록(`../qa/.agent-reports/orca-handoff/dev-deployment.md`, git 밖). 이 검증에서 서버 명령은 실행하지 않았다.

- 서버 순서: `compose.yaml` → `gcp/compose.yaml` → `compose.smtp.yaml` → `compose.mlflow.yaml` → `compose.tracking.yaml` → 서버 전용 `compose.dev-runtime.yaml`(MLflow `MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false`, 121이 저장소에 반영). 기존 인증·SMTP 설정 차이 0. Compose 프로젝트 이름은 `tracksync`.
- 롤아웃 확인 항목(계약 5절, 완료 조건 밖) 결과:

| # | 결과 |
|---|---|
| G1 | 후보 `6bc4da9` 전체 SHA 태그, 아카이브 359개 파일 해시 일치, 실행 이미지 ID·태그 대조 통과 |
| G2 | 런처 사용자 `10001` 읽기 권한, `--dev` 인자, 열린 `outbox.db` 확인 |
| G3 | 서버에서 한 번 생성한 salt를 `systemd-creds` 호스트 키 암호화 파일(0600)로 보관, 런타임 환경으로만 전달. 호스트 키 디스크 암호화 미감지 경고 |
| G4 | 백엔드 healthy, 로그인 페이지·`/api/health` 200, 비활성 경고·전송 오류 없음. **`tracking enabled` INFO 문구는 로그에서 찾지 못함**. 실제 계정 로그인 미검증 |
| G5 | 격리 임시 DB·모의 음성 처리·실제 이미지와 MLflow 조합에서 Run 두 개 `FINISHED`, `tracksync.git_sha` 일치. 실제 사용자 신규 업로드 미실행 |
| G6 | **모의만**: 자동 승인 정책이 실제 MLflow 중지를 막아, 테스트 앱 안의 이름 해석 실패로 분석 완료 → `pending` → 복구 뒤 `finalized`를 확인. 실서비스 MLflow 중단 확인은 남음(G-Z6) |
| G7 | **격리만**: 별도 임시 DB에서 추적 설정을 뺀 기동·uvicorn 헬스·outbox 보존·`quick_check` 통과. 실서비스 롤백은 실행하지 않음(G-Z6) |
| G8 | 첫 격리 시험 1 GiB OOM → 서버 전용 작업 실행 끄기 뒤 395.9 MiB / 1 GiB, `OOMKilled=false`·재시작 0. 장시간 부하 미측정(106 C4) |

- 간헐 `OutboxError`(위 간헐 실패 기록)는 원인 미확정 그대로 후속 과제다.
