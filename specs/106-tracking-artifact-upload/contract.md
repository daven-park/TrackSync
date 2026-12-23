# 106 계약

1~7절은 **확정**이며 T1~T4의 기준이다(spec "총괄 확정 결정" Q1·Q2, 2026-12-23). 8절은 선행 계약과의 관계, 9절은 로컬 MLflow 관문 L1과 G-Z5 조건 기록이다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 089·094·099·101·102·104·105 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/rest.py` (094 파일 수정) | `Operation.UPLOAD_ARTIFACT`, 신뢰 프록시 경로 검증, `upload_artifact` 요청·분류 | T1 |
| `src/setlister/tracking/outbox.py` (099 파일 수정) | `StopReason` 값 세 개 추가. 그 밖에는 바꾸지 않는다 | T2 |
| `src/setlister/tracking/sender.py` (099 파일 수정) | `LeaseRenewal`, `ArtifactUpload` 세 번째 인자, `ArtifactsUnavailableError` → 멈춤 | T2 |
| `src/setlister/tracking/uploader.py` (새 파일) | `SpoolArtifactUploader` — 스풀 읽기 → 상태별 멈춤 또는 `PUT` 11개(매니페스트 마지막) | T3 |
| `src/setlister/tracking/lifecycle.py` (101 파일 수정) | `open_tracking_runtime(..., artifact_uploads=False)` | T4 |
| `tests/tracking_upload_fixtures.py` (새 테스트 도우미) | 7절 도우미 | T1(만듦), T2~T4(덧붙임) |
| `tests/test_tracking_upload.py` (새 파일, `pytest.mark.unit`) | 파일·DB 없는 경로 검증·요청·분류 | T1 |
| `tests/test_tracking_upload_outbox.py` (새 파일, `pytest.mark.integration`) | `tmp_path` outbox + 가짜 MLflow로 전송자·업로더·수명주기 | T2~T4 |
| `tests/test_tracking_sender.py` (099 테스트) | 기존 훅 함수 **두 개의 시그니처만**: `test_events_are_delivered_in_order_and_finalized`와 `test_interrupted_terminal_delivery_is_replayed_idempotently` 안의 `def upload(key: str, run: MlflowRun) -> None:`에 세 번째 매개변수 `renew: LeaseRenewal`를 더하고 import에 `LeaseRenewal`을 더한다. 본문·단언·다른 줄은 바꾸지 않는다 | T2 |

- `rest.py`는 새 import가 없다(`re`·`httpx`·pydantic 이미 있음).
- `uploader.py`가 import하는 것: `setlister.tracking.outbox`의 `StopReason`·`TrackingOutbox`, `setlister.tracking.rest`의 `MlflowRestClient`·`MlflowRun`,
  `setlister.tracking.sender`의 `ArtifactsUnavailableError`·`LeaseRenewal`, `setlister.tracking.spool`의 `SpoolStatus`·`load_artifact_bundle`.
  **그 밖의 `setlister.*`와 `httpx`·`logging`은 import하지 않는다**(업로더는 로그를 남기지 않는다). T3 테스트가 `ast`로 확인한다.
- `sender.py`는 `uploader.py`를 import하지 않는다(업로더가 전송자의 타입을 쓴다 — 순환 없음). `lifecycle.py`는 `ArtifactUpload` import를 빼고 `SpoolArtifactUploader`를 더한다.
- `spool.py`·`recorder.py`·`payload.py`·`artifacts.py`·`batch.py`·`keys.py`·`config.py`, outbox 스키마, 102·104·105 도우미(import만), `tests/test_architecture.py`, `tests/conftest.py`,
  앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`)은 **수정하지 않는다**.
- 시계·난수·환경 변수를 새로 읽지 않는다. 시간은 전송자의 `clock_ms`. 새 의존성·락파일 변경 없음.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 구현이 하나뿐인 Protocol·추상 클래스를 만들지 않는다(`ArtifactUpload`는 099의 기존 `Callable` 별칭).
- 로그는 `logging.getLogger("setlister.tracking")`, 키·run id·경로·URI·본문을 넣지 않는다.

## 2. 업로드 요청 — `rest.py` (T1)

```python
class Operation(StrEnum):
    GET_EXPERIMENT = "get_experiment"
    CREATE_EXPERIMENT = "create_experiment"
    SEARCH_RUNS = "search_runs"
    CREATE_RUN = "create_run"
    LOG_BATCH = "log_batch"
    UPDATE_RUN = "update_run"
    SET_TAG = "set_tag"
    UPLOAD_ARTIFACT = "upload_artifact"  # 106에서 추가


ARTIFACT_PROXY_ENDPOINT = "api/2.0/mlflow-artifacts/artifacts"
ARTIFACT_UPLOAD_CONTENT_TYPE = "application/octet-stream"


def artifact_proxy_path(run: MlflowRun, path: str) -> str: ...


class MlflowRestClient:
    def upload_artifact(self, run: MlflowRun, path: str, data: bytes) -> None: ...
```

**`artifact_proxy_path(run, path)`** — 순서대로 보고 하나라도 어기면 `TrackingTransportError(Operation.UPLOAD_ARTIFACT, FailureKind.PERMANENT)`(상태·오류 코드 없음, 문구 `MLflow upload_artifact failed: permanent`):

| # | 조건 (`fullmatch`) |
|---|---|
| 1 | `run.run_id`가 `[0-9a-f]{32}` |
| 2 | `run.artifact_uri`가 `mlflow-artifacts:/([0-9]{1,19})/([0-9a-f]{32})/artifacts` (Y1 모양. 권한부 `//host`·끝 `/`·추가 경로·질의·대문자 없음) |
| 3 | 2의 둘째 그룹 `== run.run_id` |
| 4 | `path`가 `[a-z0-9_]+(?:/[a-z0-9_]+)*\.(?:json\|csv\|svg\|html)` (표 안이라 `|`를 `\|`로 적음, 104 `ARTIFACT_FILES` 11개 모두 맞음. `..`·`/` 시작·`//`·`%`·`?`·`#`·`\`·대문자·빈 문자열 거절) |

통과하면 `f"{실험 id}/{run.run_id}/artifacts/{path}"`를 돌려준다. 퍼센트 인코딩은 하지 않는다(허용 문자에 필요 없음).

**`upload_artifact(run, path, data)`**:

1. `suffix = artifact_proxy_path(run, path)` — 실패하면 **요청 없이** 위 예외.
2. `self._http.request("PUT", f"{self._base_uri}/{ARTIFACT_PROXY_ENDPOINT}/{suffix}", content=data, headers={"Content-Type": ARTIFACT_UPLOAD_CONTENT_TYPE})`. 질의·JSON 없음.
   `http`는 094 `build_http_client(timeout_seconds)`(089 ≤ 30초, `follow_redirects=False`) 그대로다.
3. 분류 — 094 3절 **멱등 열** 그대로(작업 `UPLOAD_ARTIFACT`):

   | 결과 | 종류 |
   |---|---|
   | `httpx.ConnectError`, `httpx.ConnectTimeout`, `httpx.PoolTimeout` | `TRANSIENT` (`from None`) |
   | 그 밖의 `httpx.HTTPError`(읽기·쓰기 시간 초과, `ReadError`, `WriteError`, `RemoteProtocolError` …) | `TRANSIENT` (`from None`) |
   | HTTP 408, 429, 500~599 | `TRANSIENT` + 상태 + 094 오류 코드 |
   | 그 밖의 2xx 아닌 상태(300~399 포함 — 리다이렉트를 따르지 않음) | `PERMANENT` + 상태 + 094 오류 코드 |
   | 2xx | 성공. **본문을 해석하지 않는다**(Y1: 200 빈 본문) |

- 오류 코드는 094 규칙(응답이 JSON 객체이고 `error_code`가 `^[A-Z_]{1,64}$`) 그대로다. 문구는 `TrackingTransportError`의 고정 형식뿐 — URI·경로·본문·run id가 없다.
- `request()`의 분류 부분을 내부 함수로 뽑아 함께 써도 된다. 단, 기존 7개 작업의 동작·문구·094 테스트 결과는 그대로여야 한다.
- 같은 경로 `PUT`은 덮어쓰기(Y1)라 다시 보내도 결과가 같다. 그래서 생성 작업의 `UNKNOWN_OUTCOME` 규칙이 없다.

## 3. 멈춤 이유와 훅 — `outbox.py`·`sender.py` (T2)

```python
class StopReason(StrEnum):  # outbox.py — 099 값 넷 그대로, 106이 셋 추가
    PERMANENT = "permanent"
    ATTEMPTS_EXHAUSTED = "attempts_exhausted"
    PAYLOAD_INVALID = "payload_invalid"
    CREATE_UNCONFIRMED_LIMIT = "create_unconfirmed_limit"
    ARTIFACTS_ABSENT = "artifacts_absent"
    ARTIFACTS_UNSUPPORTED_VERSION = "artifacts_unsupported_version"
    ARTIFACTS_CORRUPT = "artifacts_corrupt"
```

```python
LeaseRenewal = Callable[[], None]  # sender.py
ArtifactUpload = Callable[[str, MlflowRun, LeaseRenewal], None]  # (analysis_key, run, renew)


class ArtifactsUnavailableError(Exception):
    def __init__(self, reason: StopReason) -> None: ...  # super().__init__(reason.value)

    reason: StopReason
```

**훅 호출** — 099 6절 종료 순서 그대로(`log_batch` 묶음들 → 훅 → `update_run` → `set_tag` → `finalize`). 훅 자리만 바뀐다:
`upload_artifacts`가 있으면 `claim = renew(claim)`(099 그대로) → `self._upload_artifacts(claim.analysis_key, run, renew)`.
콜백 `renew`는 부를 때마다 `self._outbox.renew(claim, now_ms=self._clock_ms())`를 하고 `None`을 돌려준다(펜스는 DB의 소유자·만료로 판정하므로 돌려받은 `Claim`은 버린다).
리스를 잃었으면 `LeaseLostError`가 콜백 밖으로 그대로 나간다.

**예외 처리** — 099 6절 표에 한 줄을 더한다(`TrackingTransportError` 다음, `BatchLimitError` 앞):

| 잡은 예외 | 처리 | 결과 |
|---|---|---|
| `ArtifactsUnavailableError` | `stop(claim, exc.reason, exc.reason.value)`, 경고 로그 `tracking artifacts unavailable: <reason 값>` | `STOPPED` |

- 멈춤은 099 `stop` 그대로다: `state=stopped`, `stop_reason`, `next_attempt_ms=NULL`, `last_error = reason 값`, 리스 해제, `attempts` 불변. 사건·`run_id`·`identity`·스풀(105 4절)은 바뀌지 않는다.
  `stop`이 `LeaseLostError`면 `LEASE_LOST`, `SQLAlchemyError`면 `STORE_ERROR`(099 그대로).
- `update_run`·`set_tag`·`finalize`는 불리지 않는다. 종료 사건은 `pending`으로 남는다.
- **복구**: 099 `requeue(key)`가 `pending`·`attempts=0`으로 돌린다. 다음 패스는 종료 사건 처음부터(`log_batch` 멱등 → 훅) 다시 한다. 원인이 그대로면 같은 이유로 다시 멈춘다.
- 그 밖의 표 줄·`PassResult`·재전송 표(099 6절)는 그대로다. 콜백 호출은 HTTP 요청이 아니므로 재전송 표의 "요청 수"에 들어가지 않는다.

## 4. 업로더 — `uploader.py` (T3)

```python
MANIFEST_PATH = "manifest.json"


class SpoolArtifactUploader:
    def __init__(self, outbox: TrackingOutbox, client: MlflowRestClient) -> None: ...
    def __call__(self, analysis_key: str, run: MlflowRun, renew: LeaseRenewal) -> None: ...
```

`__call__` 순서:

1. `read = load_artifact_bundle(self._outbox, analysis_key)`(105 6절. `SQLAlchemyError`·빌더 예외는 잡지 않는다).
2. 상태별 — **요청을 보내기 전에**:

   | `read.status` | 처리 |
   |---|---|
   | `ABSENT` | `raise ArtifactsUnavailableError(StopReason.ARTIFACTS_ABSENT)` |
   | `UNSUPPORTED_VERSION` | `raise ArtifactsUnavailableError(StopReason.ARTIFACTS_UNSUPPORTED_VERSION)` |
   | `CORRUPT` | `raise ArtifactsUnavailableError(StopReason.ARTIFACTS_CORRUPT)` |
   | `READY` | 3으로 |

3. `files = sorted(bundle.files, key=lambda f: f.path == MANIFEST_PATH)`(안정 정렬 — 앞 열 개는 묶음 순서, `manifest.json`은 마지막).
4. `for f in files: renew(); self._client.upload_artifact(run, f.path, f.data)`. 예외(`TrackingTransportError`·`LeaseLostError` 등)는 잡지 않고 그대로 올린다 — 그 뒤 파일·매니페스트는 보내지 않는다.

- 스풀을 쓰거나 지우지 않는다(105 6절 읽기만). 로그를 남기지 않는다. 묶음 바이트를 바꾸거나 다시 검사하지 않는다(104 빌더가 출력 검사를 마쳤다).
- 결과 매핑(전송자 경유): `READY`·성공 → 099 순서대로 `update_run`·`set_tag`·`finalize`(스풀 삭제) → `FINALIZED`. 세 상태 → 3절 `STOPPED`. 경로 거절·HTTP `PERMANENT` → `record_failure(PERMANENT)` → `stopped/permanent`.
  `TRANSIENT` → 백오프 재시도(48번 뒤 `attempts_exhausted`). 빌더 예외(버그) → 099 "그 밖의 예외" 일시 실패.

## 5. 수명주기 — `lifecycle.py` (T4)

```python
def open_tracking_runtime(
    environ: Mapping[str, str],
    *,
    data_root: Path,
    transport: httpx.BaseTransport | None = None,
    clock_ms: Callable[[], int] = wall_clock_ms,
    artifact_uploads: bool = False,  # 101의 upload_artifacts: ArtifactUpload | None 대체
    interval_seconds: float = DRAIN_INTERVAL_SECONDS,
    drain_limit: int = DRAIN_LIMIT,
    join_seconds: float = STOP_JOIN_SECONDS,
) -> TrackingRuntime | None: ...
```

- 101 3절 단계 5만 바뀐다: `upload = SpoolArtifactUploader(outbox, client) if artifact_uploads else None` → `OutboxSender(..., upload_artifacts=upload)`. 기록기·전송자·업로더는 **같은 `TrackingOutbox`**, 전송자·업로더는 **같은 `MlflowRestClient`(같은 `httpx.Client`)**를 쓴다.
- 단계 5의 예외·정리 규칙(`http.close()`, `engine.dispose()`), 로그, 다른 단계는 101 그대로다.
- `api/main.py`는 `open_tracking_runtime(os.environ, data_root=pipeline.DATA_ROOT)` 그대로다 → `artifact_uploads=False` → 101과 같은 동작(**G-Z5 닫힘**). T4 테스트가 `main.py`에 `artifact_uploads`가 없음을 확인한다.

## 6. 보장과 남는 위험

| 상황 | 106이 하는 일 | 남는 위험 / 넘기는 곳 |
|---|---|---|
| MLflow 장애·`PUT` 중간 실패 | 그 예외로 099 재시도, 다음 패스는 `log_batch`부터 다시, `PUT` 11개 모두 다시(같은 바이트) | 매니페스트 없는 반쪽 묶음이 잠시 보인다 — 매니페스트 유무로 구분 |
| 앱 재시작 | 스풀에서 같은 묶음 재생성(105 R5) → 같은 바이트 | — |
| 리스 만료(느린 업로드) | `PUT`마다 갱신. 잃으면 `LEASE_LOST`, outbox 쓰기는 펜스가 막음 | 단계별 타임아웃이라 큰 본문 하나가 120초를 넘길 이론상 위험 — 겹쳐도 같은 경로·같은 바이트라 결과 같음. L1에서 시간 측정 |
| 스풀 없음·모르는 버전·손상 | 요청 없이 이유별 멈춤, 증거 보존, `requeue`로 재시도 | 멈춘 Run은 MLflow에서 파라미터·지표만 있는 `RUNNING`(`tracksync.finalized` 없음). 자동 끝내기·삭제 없음(확정 Q2). 폐기 방침은 Z6 사용자 결정(spec 후속 조건 C2) |
| `artifact_uri`가 프록시 모양이 아님 | 요청 없이 `stopped/permanent` | 직접 저장소 모드 MLflow는 v1 미지원(설정 오류). 고친 뒤 `requeue` |
| 서버가 `PUT`을 처리하고 응답 전 끊김 | `TRANSIENT` 재시도 → 같은 바이트 덮어쓰기 | 없음(멱등) |
| 큰 묶음(413 등) | `PERMANENT` 멈춤, 스풀 보존 | 업로드 상한·서버 설정은 L1·G-Z6 |
| outbox 손상·잠금 | `STORE_ERROR`(099 그대로) | 099와 같음 |

**정확히 한 번은 보장하지 않는다.** 보장하는 것은 "`finalized`면 11개 파일이 묶음과 같은 바이트로 올라갔다"와 "artifact 입력이 없으면 `finalized`가 되지 않는다"다.

## 7. 테스트 도우미 — `tests/tracking_upload_fixtures.py` (T1 만들고 T2~T4 덧붙임)

104 도우미(`live_full_artifacts`·`upload_failed_artifacts`·`backfill_artifacts`)·105 도우미(`opening_and_terminal`·`outbox_at`·`table_dump`)·`build_artifact_bundle`·`encode_artifact_facts`를 import만 한다. 합성 값만, 매번 새 객체.

```python
BASE_URI = "http://mlflow:5000"
EXPERIMENT = "TrackSync/service-analysis-dev"
OWNER = "a" * 32
OTHER_OWNER = "b" * 32
RUN_ID = "0123456789abcdef" * 2


def proxy_run(run_id: str = RUN_ID, artifact_uri: str | None = None) -> MlflowRun: ...  # T1
def recording_client(
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[MlflowRestClient, httpx.Client]: ...  # T1


class FakeClock: ...  # T2: now 속성, ms()


class ArtifactMlflow: ...  # T2: 가짜 MLflow (아래)


def spooled_outbox(
    path: Path, facts: ArtifactFacts, *, spool: bool = True
) -> tuple[Engine, TrackingOutbox]: ...  # T2
def bundle_files(facts: ArtifactFacts) -> dict[str, bytes]: ...  # T3: {path: data}
```

- `proxy_run`: `MlflowRun(run_id=run_id, start_time=1, artifact_uri=artifact_uri or f"mlflow-artifacts:/1/{run_id}/artifacts")`.
- `recording_client`: `build_http_client(5.0, transport=httpx.MockTransport(handler))`, `MlflowRestClient(BASE_URI, http)`. 호출자가 `http.close()`.
- `ArtifactMlflow`(`httpx.MockTransport` 처리기, 스레드 안전 — `threading.Lock`): `experiments/get-by-name` 404 `RESOURCE_DOES_NOT_EXIST` → `experiments/create` `{"experiment_id": "1"}` 뒤로는 200 active,
  `runs/search`(키 태그로 찾음), `runs/create`(run id `f"{n:032x}"`, `artifact_uri`는 속성 `artifact_uri`가 있으면 그 값, 없으면 `mlflow-artifacts:/1/<rid>/artifacts`), `runs/log-batch`·`runs/update`·`runs/set-tag` `{}`,
  `PUT /api/2.0/mlflow-artifacts/artifacts/1/<rid>/artifacts/<path>` → `store[path] = content`, 200 빈 본문. 모든 요청을 `requests`에, 라벨을 `labels`(`"runs/update"`·`"PUT plots/waveform.svg"` 꼴)에 남긴다.
  `fail_next: dict[str, list[Callable[[httpx.Request], httpx.Response]]]`(라벨별 한 번씩 소비), `on_put: Callable[[str], None] | None`(시계·다른 소유자 주입), `set-tag finalized`에서 `completed: threading.Event`를 켠다.
- `spooled_outbox`: `outbox_at(path)` → `opening, terminal = opening_and_terminal(facts)` → `spool=True`면 `encode_artifact_facts(facts, opening=opening, terminal=terminal)` → `add_terminal(opening, terminal, now_ms=terminal.end_time_ms, artifact_spool=…)`.
- 실패 주입은 `fail_next`·`on_put`·105 `fail_on`(필요 시)과 원시 SQL 변조만 쓴다. 제품 코드에 테스트 훅을 넣지 않는다.

## 8. 선행 계약과의 관계

| 선행 | 106이 바꾸는 것 | 바꾸지 않는 것 |
|---|---|---|
| 094 2·3절 | `Operation.UPLOAD_ARTIFACT`, `upload_artifact`(바이트 `PUT`, 2xx 본문 미해석) | `request()`, 기존 7개 작업, 분류 표, 오류 문구 형식 |
| 094 7절 | Y1로 확인된 경로 규칙을 확정(2절 `artifact_proxy_path`) | — |
| 099 5절 | `StopReason` 값 셋 추가 | 백오프·`record_failure`·`stop`·`requeue`, 스키마 |
| 099 6절 | `ArtifactUpload`에 `renew` 인자, `LeaseRenewal`, 예외 표에 `ArtifactsUnavailableError` 한 줄 | 종료 순서, `PassResult`, 재전송 표, 다른 예외 처리 |
| 101 3절 | `upload_artifacts: ArtifactUpload \| None` → `artifact_uploads: bool = False` | 다른 인자·단계·정리 |
| 101 7절 G-Z5 | 여는 조건을 9절로 구체화 | 닫힘 |
| 104 11절 Z5-Upload | 106으로 완료(L1 제외) | 묶음·매니페스트·출력 검사 |
| 105 9절 Z5-Upload, spec F1 | 106으로 완료 — 세 상태는 이유별 멈춤, 자동 성공 없음 | 스풀 계약 전부 |

이 표가 해당 선행 문서의 그 부분을 **대체**한다(그 문서들의 주석 반영은 통합 단계, spec 후속 F2).

## 9. 로컬 MLflow 관문 L1과 G-Z5 조건 (106 태스크 밖)

**L1** — 106 `Done` 뒤, 총괄이 Docker 실행을 승인할 때만. 106 구현·검증에는 쓰지 않는다.

- 조건: Y1과 같은 이미지 digest(`v3.18.2@sha256:fd627a92…`), `--network none`, 노출 포트·호스트 마운트 없음, 텔레메트리 끔, 1 CPU·1 GiB·pids 256, worker 1, 임시 SQLite·`/tmp/artifacts`, 끝나면 컨테이너 삭제.
  프로브는 `../qa/.agent-reports/orca-handoff/`의 스크립트(제품 파일 아님)이고 104 합성 사실과 106 `MlflowRestClient.upload_artifact`·`SpoolArtifactUploader`를 그대로 쓴다. 실제 데이터·Dev·포트 노출 없음.
- 확인: (1) 세 합성 사실의 `PUT` 11개 200, GET 바이트 = 묶음, (2) 같은 파일 재전송·재시도 뒤 같은 바이트, (3) 서버 컨테이너 재시작 뒤 이어 올리기, (4) 실제 `artifact_uri`가 2절 규칙을 통과,
  (5) 파일별 GET `Content-Type` 기록(판정 아님), (6) `max_size_artifacts()`(105) 묶음의 `PUT` 시간·`docker stats` 정상 상태 메모리, (7) 413 등 서버 상한 유무. 보고는 `L1-local.md`.
- L1 통과는 G-Z5를 열지 않는다.

**G-Z5를 여는 조건**(모두 참일 때 총괄이 연다): 106 `Done` · L1 통과(spec C1) · 멈춘 행 폐기 방침 사용자 결정(spec C2, Z6) · Z2가 `analysis_finished(..., artifacts=...)`와 `api/main.py`의 `artifact_uploads=True`를 **한 변경**으로 켜고 그 테스트 통과 · Dev는 G-Z6 절차(총괄 배포).
둘 중 하나만 켜면 안 된다 — 업로더만 켜면 모든 Run이 `artifacts_absent`로 멈추고, `artifacts=`만 넘기면 `finalize`가 스풀을 올리지 않고 지운다(105 계약 9절).
