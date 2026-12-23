---
id: "117"
title: Dev 전용 MLflow Compose 오버레이 (089 8절 — 고정 이미지·loopback·명시 Host/Origin, 백엔드 연결·활성화 없음)
status: Planned        # 2026-12-24 총괄 확정(D1~D6, 373fc0c 설계 그대로). T1 시작 가능(116 T3·106 C2와 무관). V1·V2는 총괄
milestone: Post-MVP
domains: [ING]
prd: [NFR-04]
depends_on: ["089", "094", "101", "106"]
---

# 117 Dev 전용 MLflow Compose 오버레이 (089 X7-Deploy, 후속-T15)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `5cdd724`(116 T2 검토 기록). 설계 커밋 `373fc0c`. 총괄 배정: 089 11절 소유권 A, 인계 `A-117-design.md`.
> **확정(2026-12-24, 총괄)**: D1~D6을 `373fc0c` 권고 그대로 승인했다 — MLflow 서비스만(백엔드 블록 없음), Y1 인덱스 digest, 엄격한 Host·Origin 허용 목록, 1 GiB 유지(Dev 미입증), `yaml.safe_load` 정적 테스트, V1·V2는 총괄. T1의 미결 설계 항목은 **없다**.
> **이 스펙은 파일 하나(`deploy/compose.mlflow.yaml`)와 그 정적 검사 테스트 하나만 만든다.** 기록을 켜지 않고(116 T3·106 C2와 무관), Dev에 배포하지 않으며, 백엔드 설정을 바꾸지 않는다.
> 정의 출처: 089 contract 8절(오버레이 초안)·spec R2·AC-16·tasks 후속-T15, 094 Y1(`Y1-local.md` — 이미지 digest·프록시 업로드), 106 contract 9절 L1·spec C1~C4(`L1-local.md` — 1 GiB 메모리), 101 contract G-Z6, 116 spec 범위 밖 표(106 C4·G-Z6).
> 실제 파일: `deploy/compose.yaml`(기준, 무수정), `deploy/Caddyfile`(무수정), `src/setlister/api/main.py:47`(`open_tracking_runtime(os.environ, ...)`), `src/setlister/tracking/config.py`(089 2절 URI 규칙), `uv.lock`(`pyyaml` 6.0.3 — `uvicorn[standard]`·`pre-commit`의 전이 의존성).

## 배경

089 8절은 Dev에서 `docker compose -p tracksync-dev -f deploy/compose.yaml -f deploy/compose.mlflow.yaml …`로 합칠 오버레이 초안을 두었다. 이미지 digest가 비어 있었고(Q4) Dev는 미검증이었다.
지금은 Y1이 `ghcr.io/mlflow/mlflow:v3.18.2@sha256:fd627a92…`(인덱스 digest, amd64 매니페스트 `sha256:1cd5c0d0…`)를 로컬에서 확인했고, L1이 같은 이미지로 업로더를 통과했다(1 CPU·1 GiB·worker 1).
남은 것은 **그 결정을 파일로 고정하고, 파일이 결정을 벗어나지 않음을 Docker 없이 검사하는 것**이다. 실행(이미지 기동·포트·IAP)은 총괄의 런타임 확인과 Dev 관문(G-Z6·106 C4) 몫이다.

### 실제 설정 대조 (읽기만, 제품 미수정)

1. **089 8절 초안의 `backend:` 블록은 기록을 켠다.** `api/main.py:47`은 `SETLISTER_TRACKING_URI`가 있으면 `open_tracking_runtime`이 outbox 파일을 만들고 전송 스레드를 시작한다(101). 소금(`SETLISTER_TRACKING_SALT`)은 비밀이라 `${…:?}`로 요구하면 오버레이를 쓰는 모든 실행이 비밀을 요구한다.
   → 117 오버레이는 **`mlflow` 서비스 하나만** 정의한다(D1). 백엔드 연결은 G-Z6(101)·106 C4·116 T3 뒤 Dev 활성화 단계에서 정한다.
2. **Host 허용 목록은 세 경로와 맞물려 있다.** 백엔드(나중) `http://mlflow:5000` → Host `mlflow:5000`(089 2절 URI 규칙 통과 예와 같음), healthcheck `http://127.0.0.1:5000/version` → `127.0.0.1:5000`, 운영자 IAP SSH `-L 127.0.0.1:15000:127.0.0.1:15000` → 브라우저 `localhost:15000`·`127.0.0.1:15000`.
   어느 하나를 바꾸면 다른 쪽도 바꿔야 하므로 테스트가 **교차 일치**를 고정한다(D3).
3. **공개 호스트가 끼어들 자리가 없다.** 기준 `compose.yaml`의 `proxy`(Caddy)만 공개 포트를 갖고 `Caddyfile`은 `mlflow`로 보내지 않는다. 오버레이는 `127.0.0.1:15000`에만 게시하고 허용 Host·Origin에 `TRACKSYNC_HOST`·와일드카드가 없다.
4. **메모리 1 GiB는 한계에 붙어 있다.** Y1 표본 1024 MiB/1 GiB(CPU 99.61%), L1 묶음별 996~1024 MiB·`OOMKilled=false`. 089가 정한 1 GiB를 유지하되 **Dev 정상 상태는 미입증**으로 남긴다(D4, 106 C4·G-Z6).
5. **기준 파일과 이름이 겹치지 않는다.** 기준은 `backend`·`frontend`·`proxy`와 `x-logging` 앵커를 쓴다. YAML 앵커는 파일을 건너지 않으므로 오버레이도 같은 값의 `x-logging`을 자기 안에 둔다.
6. **`pyyaml`은 이미 설치돼 있다.** `uv.lock`에서 직접 의존성 `uvicorn[standard]`(마커 없음)와 `pre-commit`이 끌어온다. mypy는 `packages = ["setlister"]`라 테스트의 `import yaml`이 스텁 문제를 만들지 않는다(D5).

## 범위와 완료 조건

T1 하나. 새 파일 `deploy/compose.mlflow.yaml`(계약 2절 문자 그대로)과 새 테스트 `tests/test_deploy_mlflow_overlay.py`(계약 3절). 합성 입력(저장소의 두 YAML 파일)만으로 RED → GREEN → VERIFY.
`setlister` 코드를 바꾸지 않으므로 커버리지 수치는 그대로다. Docker·네트워크·포트·`.env`·실제 데이터·Dev 없음.
완료 뒤 총괄이 계약 4절 **오프라인 병합 확인**(V1, 컨테이너 기동 없음)을 하고, 계약 5절 **런타임 확인**(V2)은 Dev 관문 전에 따로 한다 — 둘 다 117 태스크가 아니다.

바꾸지 않는 것: `deploy/compose.yaml`·`Caddyfile`·Dockerfile 둘·`deploy/README.md`, `src/`·`scripts/`·기존 테스트, `pyproject.toml`·`uv.lock`, `docs/`·`specs/README.md`·선행 스펙 문서.

## 사용자 스토리

- 운영자로서 Dev에서 `-f deploy/compose.mlflow.yaml`을 붙였을 때만 MLflow가 뜨고, 붙이지 않은 배포는 지금과 한 글자도 다르지 않길 원한다.
- 운영자로서 MLflow UI가 VM loopback과 IAP SSH 터널로만 열리고, 공개 도메인·다른 Host·다른 Origin 요청은 거절되길 원한다.
- 운영자로서 MLflow가 죽거나 안 떠도 백엔드·분석이 시작되길 원한다(의존 없음).
- 운영자로서 컨테이너를 다시 만들어도 Run·artifact가 남고, 로그가 디스크를 채우지 않길 원한다.

## 요구사항

- R1 (격리). 오버레이 최상위는 `x-logging`·`services`뿐이고 서비스는 `mlflow` 하나다. `backend`·`frontend`·`proxy`를 재정의하지 않고, `depends_on`·`env_file`·`build`·`networks`·`network_mode`·`profiles`·`secrets`가 없다.
- R2 (고정 이미지). 이미지가 Y1·L1과 같은 `ghcr.io/mlflow/mlflow:v3.18.2@sha256:fd627a926b12cc242fa12617b5709dfe3b272a842b85ede1d7117a3edd4ee5e7`이다.
- R3 (서버 설정). 명령이 계약 2절 목록 그대로다 — worker 1, SQLite 메타데이터와 artifact 디렉터리가 `/mlflow` 아래, `--serve-artifacts`(106 프록시 업로드 경로), 명시 Host·Origin 목록.
- R4 (허용 목록, NFR-04). 허용 Host는 정확히 `mlflow:5000`·`127.0.0.1:5000`·`localhost:15000`·`127.0.0.1:15000`, CORS Origin은 정확히 `http://localhost:15000`·`http://127.0.0.1:15000`. `*`·공개 호스트·`TRACKSYNC_HOST` 없음.
- R5 (loopback·IAP). 게시 포트는 `127.0.0.1:15000:5000` 하나다. 호스트 쪽 포트는 허용 Host·Origin의 15000과, 컨테이너 쪽 포트는 `--port`와 같다.
- R6 (상태 유지). 바인드 마운트 하나 — `${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}/mlflow` → `/mlflow`, `create_host_path: false`. 기준 앱 상태(`…/app`)와 다른 디렉터리다.
- R7 (자원·상태 검사·재시작·로그). `mem_limit: 1g`·`cpus: 1.0`·`pids_limit: 256`, healthcheck가 허용 Host인 `127.0.0.1:5000/version`을 부름, `restart: unless-stopped`, 로그가 기준과 같은 `json-file` 10m×3.
- R8 (비밀·활성화 없음). 파일의 `${…}` 치환은 `TRACKSYNC_STATE_DIR` 하나뿐이고 `SETLISTER_` 문자열이 없다. 환경은 `MLFLOW_DISABLE_TELEMETRY: "true"` 하나다.

## 수용 기준

- AC-1 (R1~R8 — T1). Given 저장소의 `deploy/compose.mlflow.yaml`과 `deploy/compose.yaml`, When `yaml.safe_load`로 읽으면(Docker 없음), Then 계약 3절 표의 모든 단언이 참이다 — 서비스 집합·금지 키, 이미지 문자열, 명령 목록 동등, 허용 목록 동등·와일드카드 없음, 포트·Host·Origin·`--port`·healthcheck 교차 일치, 마운트·자원·재시작·로그(기준 `x-logging`과 동등), 치환·`SETLISTER_` 부재.
  이 테스트는 `setlister`·`subprocess`·네트워크·`.env`를 쓰지 않는다.
- AC-2 (V1, 총괄 — 117 태스크 밖). 계약 4절 절차로 두 파일을 합친 `docker compose config` 결과에서 `backend`·`frontend`·`proxy`가 기준만으로 낸 결과와 같고, `mlflow`가 3절 값과 같다.

## 범위 밖 (다음 경계)

| 경계 | 내용 | 막는 것 |
|---|---|---|
| V2 런타임 확인 | 계약 5절 — 이미지 사용자·쓰기 권한, 플래그 수용, Host/Origin 거절, healthcheck, 재생성 뒤 유지, 로그 설정 | 총괄(Docker 실행 승인) |
| 백엔드 연결 | `SETLISTER_TRACKING_URI`·소금·`SETLISTER_GIT_SHA`·outbox 경로를 백엔드에 넣는 것(089 8절 `backend:` 블록) | 101 G-Z6·106 C4·116 T3(106 C2) — D1 |
| `deploy/README.md` MLflow 절 | 상태 디렉터리 생성·소유자, IAP 접속, 백업 절차(089 8절 원문) | V2(이미지 UID) 뒤, 공용 문서 |
| 089 8절 주석 | 이 스펙 계약 6절이 8절 초안을 대체함을 089에 적기 | 통합 단계(총괄) |
| Dev 배포·1 GiB 정상 상태 | Dev VM 기동·`docker stats`·OOM·재시작·동시 분석(089 AC-17) | 106 C4·G-Z6·총괄 |

## 결정 기록 (2026-12-24 총괄 확정 — `373fc0c` 권고 그대로)

- D1 백엔드 블록: **오버레이에 넣지 않는다.** 넣으면 오버레이 사용 = 기록 런타임 시작 + 소금 요구가 되어 "활성화·비밀 없음"과 116·106 관문을 건너뛴다. 대안: 089 초안 그대로 — 활성화 관문 우회.
- D2 이미지: **Y1 인덱스 digest `sha256:fd627a92…`** (멀티 아키텍처 인덱스 — VM 아키텍처에 맞는 매니페스트를 고름). 대안: amd64 매니페스트 `sha256:1cd5c0d0…` — VM이 amd64가 아니면 실패.
- D3 허용 목록: **089 8절 값 그대로 + 교차 일치 단언.** 포트 15000은 IAP 터널 로컬 포트와 묶인다. 대안: 기본값(미지정) — `mlflow:5000`이 기본 허용에 없을 수 있고 동작이 버전에 묶인다.
- D4 메모리: **1 GiB 유지, Dev 미입증으로 기록.** 올리려면 Dev 관측 근거와 사용자 결정이 필요하다(106 C4). 대안: 미리 상향 — 근거 없는 VM 자원 소비.
- D5 검사 방법: **테스트가 `yaml.safe_load`로 정적 검사**(의존성 변경 없음, 전이 설치 확인됨). `pyyaml`이 사라지면 `ImportError`로 실패한다(건너뛰지 않음). 대안: 정규식 — 앵커·목록 동등 검사가 약함 / 직접 의존 선언 — 락파일 변경(이 스펙 금지).
- D6 검증 분리: **T1은 파일 검사만, `docker compose config`(V1)와 컨테이너 실행(V2)은 총괄.** 테스트 파이프라인에 Docker를 넣지 않는다(CI·Windows에 없음).

## 미결 사항

T1의 미결 설계 항목: **없음**. V1(계약 4절)·V2(계약 5절)는 117 태스크가 아니라 총괄 확인이다.

| # | 질문 | 누가 | 막는 것 |
|---|---|---|---|
| Q1 | D1~D6 확정 | 총괄 | **확정**(2026-12-24, `373fc0c` 권고 그대로) |
