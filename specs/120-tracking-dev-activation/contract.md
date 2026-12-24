# 120 계약

2절이 T1, 3절이 T2의 기준이다(값·키·순서·문구를 그대로 복사한다). 4·5절은 총괄 절차이며 120 태스크가 아니다.
여기 적지 않은 089·101·106·116·117 계약은 **바뀌지 않는다**(`src/` 무수정).

## 1. 파일

| 파일 | 책임 | 태스크 |
|---|---|---|
| `scripts/live_tracking.py` (수정) | `--dev` 모드 — 이미지 CMD 옵션으로 서빙, 릴리스 SHA 필수 | T1 |
| `tests/test_live_tracking_dev_launcher.py` (새) | 런처 모드 테스트(`pytestmark = pytest.mark.integration`) | T1 |
| `deploy/compose.tracking.yaml` (새) | Dev 활성화 오버레이 — `backend` 명령·환경·런처 마운트 | T2 |
| `tests/test_deploy_tracking_overlay.py` (새) | 세 YAML의 정적 검사(`pytestmark = pytest.mark.unit`) | T2 |

## 2. 런처 (T1)

### 2.1 `scripts/live_tracking.py` — 문자 그대로

```python
"""Run the TrackSync API with live MLflow analysis tracking (specs/116, 120).

Local opt-in by default; ``--dev`` serves with the Dev image CMD options.
"""

import argparse
import os
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--dev", action="store_true", help="serve like deploy/backend.Dockerfile CMD")
    args = parser.parse_args(argv)
    if args.dev and (args.host is not None or args.port is not None):
        parser.error("--dev serves with the Dev image options; drop --host and --port")
    if args.dev and not os.environ.get("SETLISTER_GIT_SHA"):
        parser.error("Dev live tracking needs SETLISTER_GIT_SHA (the release commit)")

    import uvicorn

    from setlister.api.main import app
    from setlister.pipeline.live_tracking import install_live_tracking
    from setlister.tracking.lifecycle import TrackingRuntime

    def runtime() -> TrackingRuntime | None:
        value = getattr(app.state, "tracking", None)
        return value if isinstance(value, TrackingRuntime) else None

    if not install_live_tracking(os.environ, runtime=runtime):
        parser.error("live tracking needs a valid SETLISTER_TRACKING_URI configuration")
    if args.dev:
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=8000,
            workers=1,
            root_path="/api",
            proxy_headers=True,
            forwarded_allow_ips="*",
            access_log=False,
        )
    else:
        uvicorn.run(
            app,
            host="127.0.0.1" if args.host is None else args.host,
            port=8000 if args.port is None else args.port,
            workers=1,
        )


if __name__ == "__main__":
    main()
```

- 거절 둘(모드 충돌·SHA 없음)은 무거운 import와 훅 설치 **앞**이다. 세 번째 거절(설정 무효)은 116 그대로.
- 로컬 모드 호출은 116 `test_launcher_installs_before_serving`의 `assert_called_once_with(main.app, host="127.0.0.1", port=8000, workers=1)`를 그대로 만족한다.
- 새 상수·새 함수·새 모듈 없음. `Any`·`# type: ignore` 없음.

### 2.2 이미지 CMD ↔ Dev 인자 대응 (테스트 상수)

`deploy/backend.Dockerfile`의 `CMD ` 줄 뒤 JSON(`json.loads`)이 정확히 아래 목록이어야 하고(무수정 확인), Dev `uvicorn.run` 키워드가 오른쪽 열과 같아야 한다.

| CMD 항목 | `uvicorn.run` 키워드 |
|---|---|
| `"uvicorn", "setlister.api.main:app"` | 첫 위치 인자 `main.app` |
| `"--host", "0.0.0.0"` | `host="0.0.0.0"` |
| `"--port", "8000"` | `port=8000` |
| `"--workers", "1"` | `workers=1` |
| `"--root-path", "/api"` | `root_path="/api"` |
| `"--proxy-headers"` | `proxy_headers=True` |
| `"--forwarded-allow-ips=*"` | `forwarded_allow_ips="*"` |
| `"--no-access-log"` | `access_log=False` |

테스트 상수: `IMAGE_CMD = ["uvicorn", "setlister.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--root-path", "/api", "--proxy-headers", "--forwarded-allow-ips=*", "--no-access-log"]`,
`DEV_SERVE = {"host": "0.0.0.0", "port": 8000, "workers": 1, "root_path": "/api", "proxy_headers": True, "forwarded_allow_ips": "*", "access_log": False}`.

### 2.3 T1 테스트 (`tests/test_live_tracking_dev_launcher.py`)

준비는 116 `test_live_tracking_activation.py`와 같다 — autouse `f.isolated_pipeline(monkeypatch, tmp_path)`(훅 `None` 복원), `launcher` 픽스처(`scripts`를 `syspath_prepend`, `import live_tracking`),
`monkeypatch.setattr(uvicorn, "run", Mock(...))`. 환경은 `monkeypatch.setenv`/`delenv`로만: `ENV = {"SETLISTER_TRACKING_URI": f.CONFIG.uri, "SETLISTER_TRACKING_SALT": "s" * 32}`, `SHA = "abc1234"`.
기존 `test_live_tracking_activation.py`는 수정하지 않는다(픽스처 복사는 새 파일 안에서). 네트워크·포트·서브프로세스 없음.

| 테스트 | 단언 |
|---|---|
| `test_dev_mode_serves_with_the_image_cmd_options` | `ENV`+`SETLISTER_GIT_SHA=SHA`, `main(["--dev"])` → `run`이 `serve` 부작용 안에서 `isinstance(pipeline.ANALYSIS_HOOKS, pipeline.AnalysisHooks)`를 보고, `run.assert_called_once_with(main.app, **DEV_SERVE)`. 같은 테스트에서 Dockerfile `CMD` JSON == `IMAGE_CMD` |
| `test_dev_mode_needs_the_release_sha` | `ENV`만(`SETLISTER_GIT_SHA` delenv) → `SystemExit` 코드 2, stderr에 `Dev live tracking needs SETLISTER_GIT_SHA (the release commit)`, `run` 호출 없음, 훅 `None` |
| `test_dev_mode_refuses_a_local_host_or_port` | `parametrize("extra", [["--host", "127.0.0.1"], ["--port", "9000"]])`, `ENV`+SHA, `main(["--dev", *extra])` → 코드 2, stderr에 `--dev serves with the Dev image options; drop --host and --port`, `run` 없음, 훅 `None` |
| `test_dev_mode_keeps_the_configuration_check` | `ENV`+`SETLISTER_GIT_SHA="NOT-HEX"` → 코드 2, stderr에 116 문구 `live tracking needs a valid SETLISTER_TRACKING_URI configuration`, `run` 없음, 훅 `None` |
| `test_local_mode_accepts_an_explicit_host_and_port` | `ENV`, `main(["--host", "0.0.0.0", "--port", "9000"])` → `run.assert_called_once_with(main.app, host="0.0.0.0", port=9000, workers=1)` |

RED: `--dev` 인자가 없어 `SystemExit(2)`(argparse "unrecognized arguments") 또는 키워드 불일치 — 첫 테스트·셋째 테스트 실패. 로컬 테스트는 기존 코드에서도 통과할 수 있다(회귀 고정용).

## 3. 활성화 오버레이 (T2)

### 3.1 `deploy/compose.tracking.yaml` — 문자 그대로

```yaml
# Dev only, after compose.mlflow.yaml:
#   docker compose -p tracksync-dev -f deploy/compose.yaml [server overlays] -f deploy/compose.mlflow.yaml -f deploy/compose.tracking.yaml ...
# Turns on live MLflow analysis tracking (specs/120). Drop this file to return to the image CMD.
services:
  backend:
    command: [python, /opt/tracksync/live_tracking.py, --dev]
    environment:
      SETLISTER_TRACKING_URI: http://mlflow:5000
      SETLISTER_TRACKING_EXPERIMENT: TrackSync/service-analysis-dev
      SETLISTER_TRACKING_SALT: ${SETLISTER_TRACKING_SALT:?set SETLISTER_TRACKING_SALT}
      SETLISTER_GIT_SHA: ${TRACKSYNC_RELEASE_TAG:?set TRACKSYNC_RELEASE_TAG}
    volumes:
      - type: bind
        source: ../scripts/live_tracking.py
        target: /opt/tracksync/live_tracking.py
        read_only: true
        bind:
          create_host_path: false
```

- 상대 경로는 첫 `-f` 파일의 디렉터리(`deploy/`) 기준이다(기준 `./Caddyfile`과 같은 규칙) → 저장소의 `scripts/live_tracking.py`.
- `python`은 이미지 `PATH` 앞의 `/app/.venv/bin/python`이다. 사용자 `10001`, `init: true`, healthcheck, 로그, 재시작은 기준 그대로(오버레이가 건드리지 않음).

### 3.2 T2 테스트 (`tests/test_deploy_tracking_overlay.py`)

읽기: `ROOT = Path(__file__).resolve().parents[1]`, `yaml.safe_load((ROOT / "deploy" / name).read_text(encoding="utf-8"))`, 원문 검사는 같은 문자열. `subprocess`·네트워크·`.env`·실제 `os.environ` 없음.
상수: `COMMAND = ["python", "/opt/tracksync/live_tracking.py", "--dev"]`, `ENVIRONMENT`(3.1 매핑 네 줄 그대로 — 치환식 문자열 포함), `VOLUME`(3.1 볼륨 항목 매핑), `SUBSTITUTIONS = ["SETLISTER_TRACKING_SALT:?set SETLISTER_TRACKING_SALT", "TRACKSYNC_RELEASE_TAG:?set TRACKSYNC_RELEASE_TAG"]`.

| 테스트 | 단언 |
|---|---|
| `test_overlay_only_adds_the_backend_launch` | 최상위 키 == `{"services"}`, `services` 키 == `{"backend"}`, `backend` 키 == `{"command", "environment", "volumes"}`(그래서 `ports`·`expose`·`network_mode`·`networks`·`depends_on`·`healthcheck`·`logging`·`image`·`build`·`env_file`·`restart` 없음). 기준 `compose.yaml`의 `backend`에 `command`가 없다(오버레이를 빼면 이미지 CMD) |
| `test_backend_runs_the_mounted_launcher_in_dev_mode` | `command == COMMAND`. `volumes == [VOLUME]`. `VOLUME["target"] == command[1]`. `(ROOT / "deploy" / VOLUME["source"]).resolve() == (ROOT / "scripts" / "live_tracking.py").resolve()`이고 그 파일이 있다. target이 기준 `backend` 볼륨 target(`/srv/tracksync`)과 다르고 그 아래도 아니다 |
| `test_tracking_environment_reaches_the_dev_mlflow` | `environment == ENVIRONMENT`. URI의 `host:port`(`mlflow:5000`)가 `compose.mlflow.yaml` `--allowed-hosts=` 목록에 있고, 서비스 이름 `mlflow`가 그 파일 `services`에 있다. 기준 `backend.environment`와 키가 겹치지 않는다 |
| `test_overlay_secrets_come_only_from_the_runtime` | 원문의 `re.findall(r"\$\{([^}]*)\}", text) == SUBSTITUTIONS`. 원문에 `SETLISTER_TRACKING_OUTBOX_PATH`·`SETLISTER_TRACKING_TIMEOUT_SECONDS`가 없다. 소금 줄 값이 치환식 그대로(리터럴 소금 없음) |
| `test_substituted_environment_is_a_valid_dev_configuration` | `ENVIRONMENT`의 두 치환식을 합성 값(`"s" * 32`, `"abc1234"`)으로 바꾼 매핑을 `setlister.tracking.config.load_tracking_config`에 넣으면 `uri == "http://mlflow:5000"`, `experiment == "TrackSync/service-analysis-dev"`, `git_sha == "abc1234"`, `salt == b"s" * 32` |

RED: 파일이 없어 `FileNotFoundError`(모든 테스트). 테스트와 파일을 같은 커밋에 둔다(태스크 1개 = 커밋 1개).

## 4. 오프라인 병합 확인 (총괄, T2 뒤 — 컨테이너 기동 없음, AC-4)

117 계약 4절과 같은 격리: 새 임시 디렉터리에 `compose.yaml`·`compose.mlflow.yaml`·`compose.tracking.yaml`과 빈 `../scripts/live_tracking.py` 자리(상대 경로 해석용)를 둔다. `env -i`, `COMPOSE_DISABLE_ENV_FILE=1`,
합성 값만(`TRACKSYNC_STATE_DIR=/synthetic/state TRACKSYNC_MODEL_DIR=/synthetic/models TRACKSYNC_HOST=synthetic.invalid TRACKSYNC_RELEASE_TAG=abc1234 SETLISTER_JWT_SECRET=synthetic SETLISTER_SESSION_SECRET=synthetic SETLISTER_TRACKING_SALT=<합성 32바이트>`).
`config --format json`을 (a) 기준+mlflow, (b) 기준+mlflow+tracking으로 뽑는다. 서버 gcp·SMTP 오버레이가 있으면 실제 순서대로 둘 다에 넣는다(그 파일은 서버에서만, 출력은 저장하지 않음).

판정: (1) 종료 코드 0, (2) 서비스 집합이 같다, (3) `frontend`·`proxy`·`mlflow`가 (a)·(b)에서 같다, (4) (b) `backend`는 (a) `backend`에 `command`(3.1 목록)·환경 네 키·볼륨 하나만 더한 것이다(포트·`depends_on`·healthcheck·로그 같음),
(5) `TRACKSYNC_RELEASE_TAG`나 소금이 비면 (b)가 `:?` 문구로 실패한다, (6) 출력에 실제 비밀이 없다(합성 값뿐). 끝나면 임시 디렉터리 삭제.

## 5. 롤아웃·롤백 확인 항목 (총괄, Dev 관문 — 120 완료 조건 아님)

| # | 확인 | 이유 |
|---|---|---|
| G1 | 릴리스 판 일치(서버 아카이브에 `.git` 없음 — 총괄 확정 대체 절차): (a) 깨끗한 로컬 후보 체크아웃(`git status --porcelain` 빈 출력)의 `git rev-parse HEAD` 전체 40자 소문자 hex를 `TRACKSYNC_RELEASE_TAG`(이미지 태그·`SETLISTER_GIT_SHA`)로 쓴다. (b) 서버 아카이브의 `scripts/live_tracking.py`와 앱 소스(`src/`) 파일별 SHA-256이 후보 커밋(`git archive`)과 같다. (c) 실행 중 `backend` 컨테이너의 이미지가 그 태그이고 이미지 ID가 그 후보로 빌드한 이미지와 같다. 서버 전용 배포 파일(gcp·SMTP 오버레이 등)은 아카이브와 따로 보존한다 | 마운트된 런처와 이미지 패키지가 같은 판이어야 함 |
| G2 | `scripts/live_tracking.py`가 사용자 `10001`에게 읽힌다(0644 등) | 읽기 전용 바인드 |
| G3 | 소금은 서버 비밀 저장소에서 셸 환경으로만 넣고 재배포마다 같은 값이다. 명령 기록·로그·저장소에 남기지 않는다 | 089 가명 안정성 |
| G4 | 기동 로그에 `tracking enabled`, 백엔드 `healthy`, `/api` 경로·로그인 정상, 접근 로그 없음 | R1·R9 |
| G5 | 새 분석 하나 → `TrackSync/service-analysis-dev`에 Run 하나(`git_sha` 태그 == 릴리스), outbox `finalized` | 활성화 |
| G6 | MLflow를 멈춘 채 분석 하나 → 분석 완료, outbox 대기, MLflow 재기동 후 전송 | R6 |
| G7 | 롤백: 활성 분석 없음 확인 → `-f deploy/compose.tracking.yaml` 빼고 `up -d --no-build` → 이미지 CMD로 뜨고 `tracking enabled` 로그가 없음(설정 없음 → 런타임 `None`, 116 R10), outbox 파일은 보존(106 C2) | R9 |
| G8 | 106 C4 자원(`docker stats`·`OOMKilled`) | 범위 밖, 총괄 |
