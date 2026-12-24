# 117 계약

2·3절이 T1의 기준이다(값·키·순서를 그대로 복사한다). 4·5절은 총괄 확인 절차이며 T1 범위가 아니다. 6절은 089 8절과의 관계다.
여기 적지 않은 089·094·099·101·106·116 계약은 **바뀌지 않는다.**

> **현재 계약 대체(2026-12-24, [121](../121-mlflow-job-execution-off/contract.md))**: 2절 `environment` 블록과 3절 `test_overlay_carries_no_secrets_or_tracking_activation`의 `environment` 단언은 121 계약이 대체한다 — 현재 값은 `{"MLFLOW_DISABLE_TELEMETRY": "true", "MLFLOW_SERVER_ENABLE_JOB_EXECUTION": "false"}`(Dev 1 GiB OOM 대응, 서버 전용). 아래 2·3절 원문과 4·5절은 117 당시 기록으로 그대로 둔다.

## 1. 파일

| 파일 | 책임 | 태스크 |
|---|---|---|
| `deploy/compose.mlflow.yaml` (새) | Dev 전용 MLflow 서비스 하나 | T1 |
| `tests/test_deploy_mlflow_overlay.py` (새) | 두 YAML 파일의 정적 검사(`pytestmark = pytest.mark.unit`) | T1 |

그 밖의 파일은 바꾸지 않는다(spec "범위와 완료 조건").

## 2. 오버레이 — 문자 그대로

(117 당시 원문. `environment`는 121이 대체 — 맨 위 주석.)

```yaml
# Dev only: docker compose -p tracksync-dev -f deploy/compose.yaml -f deploy/compose.mlflow.yaml ...
# MLflow stays on VM loopback (IAP SSH tunnel to 127.0.0.1:15000). The backend is not wired here (spec 117 D1).
x-logging: &logging
  driver: json-file
  options:
    max-size: 10m
    max-file: "3"

services:
  mlflow:
    image: ghcr.io/mlflow/mlflow:v3.18.2@sha256:fd627a926b12cc242fa12617b5709dfe3b272a842b85ede1d7117a3edd4ee5e7
    command:
      - mlflow
      - server
      - --host=0.0.0.0
      - --port=5000
      - --workers=1
      - --backend-store-uri=sqlite:////mlflow/mlflow.db
      - --artifacts-destination=/mlflow/artifacts
      - --serve-artifacts
      - --allowed-hosts=mlflow:5000,127.0.0.1:5000,localhost:15000,127.0.0.1:15000
      - --cors-allowed-origins=http://localhost:15000,http://127.0.0.1:15000
    environment:
      MLFLOW_DISABLE_TELEMETRY: "true"
    ports:
      - "127.0.0.1:15000:5000"
    volumes:
      - type: bind
        source: ${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}/mlflow
        target: /mlflow
        bind:
          create_host_path: false
    mem_limit: 1g
    cpus: 1.0
    pids_limit: 256
    healthcheck:
      test: [CMD, python, -c, "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/version', timeout=3).close()"]
      interval: 15s
      timeout: 5s
      retries: 8
      start_period: 30s
    restart: unless-stopped
    logging: *logging
```

- `--host=0.0.0.0`은 **컨테이너 안** 바인드다(나중에 같은 Compose 네트워크의 백엔드가 `mlflow:5000`으로 닿게). 호스트 노출은 `ports`의 `127.0.0.1`이 막는다.
- `x-logging`은 기준 `compose.yaml`과 같은 값이다(YAML 앵커는 파일을 건너지 않는다).
- `backend:` 블록이 없다(spec D1). `depends_on`이 없으므로 MLflow가 안 떠도 다른 서비스는 시작한다.

## 3. 테스트 단언 (`tests/test_deploy_mlflow_overlay.py`)

읽기: `ROOT = Path(__file__).resolve().parents[1]`, `yaml.safe_load((ROOT / "deploy" / name).read_text(encoding="utf-8"))`, 원문 검사는 같은 `read_text` 문자열.
`setlister`·`subprocess`·`os.environ`·네트워크·`.env`를 쓰지 않는다. 기대값은 테스트 파일 상단 상수로 두고(아래 이름), 다른 파일로 나누지 않는다.

상수: `IMAGE`(2절 이미지 문자열), `COMMAND`(2절 `command` 목록), `ALLOWED_HOSTS = ("mlflow:5000", "127.0.0.1:5000", "localhost:15000", "127.0.0.1:15000")`, `CORS_ORIGINS = ("http://localhost:15000", "http://127.0.0.1:15000")`, `STATE_SOURCE = "${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}/mlflow"`.

| 테스트 | 단언 |
|---|---|
| `test_overlay_defines_only_the_mlflow_service` | 최상위 키 집합 == `{"x-logging", "services"}`. `services` 키 == `{"mlflow"}`. 기준 `compose.yaml`의 서비스 집합(`backend`·`frontend`·`proxy`)과 교집합 없음. `mlflow` 키에 `depends_on`·`env_file`·`build`·`networks`·`network_mode`·`profiles`·`secrets`·`expose`·`extra_hosts`·`privileged`·`cap_add`가 하나도 없다 |
| `test_image_is_pinned_to_the_verified_digest` | `image == IMAGE`. `"@sha256:"`를 포함하고 그 뒤가 64자 소문자 hex |
| `test_server_command_is_exact` | `command == list(COMMAND)`. `--workers=1`·`--serve-artifacts`가 각각 정확히 한 번. `--backend-store-uri=sqlite:////mlflow/`·`--artifacts-destination=/mlflow/`로 시작하는 항목이 각 하나 |
| `test_host_and_origin_allowlists_are_private_and_explicit` | `--allowed-hosts=` 값을 `,`로 나눈 튜플 == `ALLOWED_HOSTS`, `--cors-allowed-origins=` 값 == `CORS_ORIGINS`. 모든 항목에 `*`가 없고, 허용 Host의 호스트 부분 ⊆ `{"mlflow", "127.0.0.1", "localhost"}`, Origin은 모두 `http://`로 시작하고 호스트 부분 ⊆ `{"127.0.0.1", "localhost"}`. 원문에 `TRACKSYNC_HOST`가 없다 |
| `test_port_is_loopback_only_and_matches_the_tunnel` | `ports == ["127.0.0.1:15000:5000"]`. 그 `host_port`(15000)로 `localhost:`·`127.0.0.1:` Host 둘과 Origin 둘이 모두 존재. 컨테이너 포트(5000) == `--port=` 값, 그리고 `mlflow:5000`·`127.0.0.1:5000`이 허용 Host에 있음 |
| `test_health_probe_reaches_an_allowed_host` | `healthcheck.test[:3] == ["CMD", "python", "-c"]`, 넷째 문자열에서 `http://([^/']+)(/[^']*)`로 뽑은 Host == `"127.0.0.1:5000"`(허용 Host에 있음)·경로 == `"/version"`. `interval`·`timeout`·`retries`·`start_period` == `"15s"`·`"5s"`·`8`·`"30s"` |
| `test_state_is_one_private_bind_mount` | `volumes == [{"type": "bind", "source": STATE_SOURCE, "target": "/mlflow", "bind": {"create_host_path": False}}]`. 기준 `backend` 볼륨 `source`와 다르다. `--backend-store-uri`·`--artifacts-destination`의 경로가 `/mlflow/`(target) 아래 |
| `test_resources_restart_and_log_rotation` | `mem_limit == "1g"`, `cpus == 1.0`, `pids_limit == 256`, `restart == "unless-stopped"`. `logging == overlay["x-logging"] == base["x-logging"]` (`{"driver": "json-file", "options": {"max-size": "10m", "max-file": "3"}}`) |
| `test_overlay_carries_no_secrets_or_tracking_activation` | 원문의 `re.findall(r"\$\{([^}]*)\}", text) == ["TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR"]`. 원문에 `SETLISTER_`가 없다. `environment == {"MLFLOW_DISABLE_TELEMETRY": "true"}` |

RED: 파일이 없어 `FileNotFoundError`(모든 테스트). 테스트를 먼저 커밋하지 않고 같은 커밋에 둘 다 넣는다(태스크 1개 = 커밋 1개).

## 4. V1 오프라인 병합 확인 (총괄, T1 뒤 — 컨테이너 기동 없음)

실제 `.env`·상태 디렉터리·포트·네트워크를 쓰지 않는다. **새 임시 디렉터리에 두 파일만 복사**해 `.env` 자동 로드가 일어날 자리를 없애고, 환경도 비운다.

```bash
tmp=$(mktemp -d) && cp deploy/compose.yaml deploy/compose.mlflow.yaml "$tmp"/
syn='TRACKSYNC_STATE_DIR=/synthetic/state TRACKSYNC_MODEL_DIR=/synthetic/models TRACKSYNC_HOST=synthetic.invalid
     SETLISTER_JWT_SECRET=synthetic SETLISTER_SESSION_SECRET=synthetic'
env -i PATH="$PATH" HOME="$tmp" COMPOSE_DISABLE_ENV_FILE=1 $syn docker compose --project-directory "$tmp" -p tracksync-dev \
  -f "$tmp/compose.yaml" config --no-env-resolution --format json > "$tmp/base.json"
env -i PATH="$PATH" HOME="$tmp" COMPOSE_DISABLE_ENV_FILE=1 $syn docker compose --project-directory "$tmp" -p tracksync-dev \
  -f "$tmp/compose.yaml" -f "$tmp/compose.mlflow.yaml" config --no-env-resolution --format json > "$tmp/merged.json"
```

(Windows에서는 Git Bash 또는 WSL. `HOME`을 임시 디렉터리로 두어 사용자 Docker 설정의 영향을 줄이되, 엔진 연결이 필요 없는 `config`라 컨텍스트가 없어도 된다.)

판정: (1) 두 명령 종료 코드 0, (2) `merged.services` 키 == `base.services` 키 ∪ `{"mlflow"}`, (3) `backend`·`frontend`·`proxy`가 두 JSON에서 같다(`depends_on`·`environment` 포함 — 백엔드에 `SETLISTER_TRACKING_*` 없음),
(4) `merged.services.mlflow`가 3절 값과 같다 — `ports[0]`이 `host_ip: 127.0.0.1`·`published: "15000"`·`target: 5000`, 볼륨 `source: /synthetic/state/mlflow`, `mem_limit`이 1 GiB, (5) 출력·명령에 실제 비밀·경로가 없다(합성 값뿐). 끝나면 `$tmp` 삭제.

## 5. V2 런타임 확인 (총괄, Dev 관문 전 — 117 완료 조건 아님)

Y1·L1과 같은 격리(`--network none` 또는 전용 내부 네트워크, 공개 포트·실제 데이터 없음, 합성 상태 디렉터리, 끝나면 삭제)에서 확인할 항목:

| # | 확인 | 이유 |
|---|---|---|
| V2-1 | 이미지 기본 사용자 UID·GID, 그 사용자로 `/mlflow`에 `mlflow.db`·`artifacts/` 생성 가능 | 상태 디렉터리 소유자(089 8절 `install -d`) |
| V2-2 | `mlflow server --help`에 `--allowed-hosts`·`--cors-allowed-origins`·`--workers`·`--serve-artifacts`·`--artifacts-destination`가 있고 2절 명령으로 기동 | 플래그 수용 |
| V2-3 | healthcheck가 `healthy`, `/version` 200 | 상태 검사 |
| V2-4 | Host `mlflow:5000`(같은 네트워크의 다른 컨테이너)·`127.0.0.1:5000` 200, Host `evil.invalid`·`synthetic.invalid` 거절, 허용 밖 Origin의 CORS 사전 요청 거절 | 허용 목록이 실제로 걸림 |
| V2-5 | Run 하나를 만든 뒤 `up -d --force-recreate mlflow`·재시작 → Run·artifact 유지 | 상태 유지 |
| V2-6 | `docker inspect`의 `LogConfig`(json-file 10m×3)·`RestartPolicy`·`Memory`·`NanoCpus`·`PidsLimit` | 회전·자원 |
| V2-7 | 정상 상태 `docker stats` 표본·`OOMKilled` | 1 GiB 여유(Y1·L1 상한 근접) — 결과는 106 C4로 넘김 |

## 6. 089 8절과의 관계

이 계약 2절이 089 contract 8절의 YAML 초안을 **대체**한다. 차이: `backend:` 블록 삭제(spec D1), digest 채움(D2), 앵커·포트·볼륨을 블록 문법으로. 그 밖의 8절 본문(버전 근거, IAP SSH 명령·권한·방화벽, 상태 디렉터리·백업)은 그대로 유효하며 `deploy/README.md` MLflow 절(범위 밖)로 옮겨질 내용이다.
089 문서에 이 대체를 적는 것은 통합 단계(총괄)다.
