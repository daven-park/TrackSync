# 106 태스크

이 스펙의 태스크는 T1~T4다. 제품 파일은 `src/setlister/tracking/rest.py`·`outbox.py`(`StopReason`만)·`sender.py`·`uploader.py`(새)·`lifecycle.py`만,
테스트는 `tests/tracking_upload_fixtures.py`(새)·`tests/test_tracking_upload.py`(새, unit)·`tests/test_tracking_upload_outbox.py`(새, integration)와 `tests/test_tracking_sender.py`의 훅 시그니처 두 곳(T2)만 바꾼다.
파이프라인 연결·`api/main.py`·로컬 MLflow(L1)·Dev는 spec.md "후속 연동"이다. **G-Z5는 닫힌 채로 남는다.**

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~7절에서 **그대로 복사**한다. 8·9절은 범위가 아니다.
- 기준: `3658142`(105 Done) 위 106 설계 커밋. spec.md "총괄 확정 결정" Q1(선행 계약 세 곳 대체 승인, 업로드 기본 꺼짐·훅 없는 동작 보존·파이프라인 연결 없음)·Q2(멈춘 행 보존, 자동 끝내기·삭제 없음, 폐기 방침은 Z6)를 따른다. **미결 사항 없음 — T1부터 순서대로 시작한다.**
  spec "후속 조건" C1~C4는 G-Z5·Dev 조건이며 태스크 범위가 아니다. 폐기·끝내기 코드를 만들지 않는다.
- **수정 파일이 아닌 것**: `spool.py`·`recorder.py`·`payload.py`·`artifacts.py`·`batch.py`·`keys.py`·`config.py`, outbox 스키마·테이블, 앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`),
  102·104·105 도우미(`tests/tracking_payload_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/tracking_spool_fixtures.py` — import만), 094·099·101·104·105의 다른 테스트, `tests/test_architecture.py`, `tests/conftest.py`,
  의존성·락파일·배포 설정·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- 094·099·101·105 기존 테스트는 T2의 훅 시그니처 두 곳 말고는 **고치지 않고 그대로 통과**해야 한다(`rest.py`의 기존 작업 동작 불변, `StopReason`은 값 추가뿐, `open_tracking_runtime`의 바뀐 인자는 기존 테스트가 쓰지 않음).
- 테스트 티어: 파일·DB 없는 테스트는 `tests/test_tracking_upload.py`(`pytestmark = pytest.mark.unit`), `tmp_path` outbox를 쓰는 테스트는 `tests/test_tracking_upload_outbox.py`(`pytestmark = pytest.mark.integration`).
  공통 입력은 `tests/tracking_upload_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지). 엔진은 `try`/`finally`로 `dispose()`, `httpx.Client`는 `with` 또는 `close()`.
- 네트워크는 `httpx.MockTransport`뿐이다. 실제 MLflow·Docker·고정 포트·`data/`·`.env`·실제 DB·e2e를 쓰지 않는다. 합성 사실(104·105 도우미)만 쓴다. 시간은 `FakeClock`(시계·`sleep` 금지, T4 스레드 대기는 `threading.Event.wait(10)`만).
- 백엔드 VERIFY: `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 오류·로그 단언은 계약 문구를 복사한다. 키·run id·경로·URI·본문이 오류·로그에 없음을 단언할 때는 `str(exc)`·`caplog.text`·`last_error`에 대해 `not in`으로 본다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T3 |
| AC-6 | T3 |
| AC-7 | T3 |
| AC-8 | T3 |
| AC-9 | T3 |
| AC-10 | T4 |

## 태스크

### T1 신뢰 프록시 경로로만 artifact 바이트를 PUT하고 멱등 작업으로 분류한다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_tracking_upload.py::test_upload_puts_bytes_to_the_trusted_proxy_path, tests/test_tracking_upload.py::test_untrusted_upload_destinations_are_refused_without_a_request, tests/test_tracking_upload.py::test_upload_results_are_classified_as_idempotent (+ 094 `test_tracking_rest` 무수정 통과)
- 수정 파일: src/setlister/tracking/rest.py, tests/tracking_upload_fixtures.py, tests/test_tracking_upload.py
- 메모:
  - contract 2절: `Operation.UPLOAD_ARTIFACT`, `ARTIFACT_PROXY_ENDPOINT`, `ARTIFACT_UPLOAD_CONTENT_TYPE`, `artifact_proxy_path`(규칙 1~4 순서), `MlflowRestClient.upload_artifact`. 도우미(contract 7절) `BASE_URI`·`RUN_ID`·`proxy_run`·`recording_client`만(나머지는 T2·T3).
  - `test_upload_puts_bytes_to_the_trusted_proxy_path`(parametrize: 104 `ARTIFACT_FILES`의 경로 11개 전부): 처리기가 요청을 모으고 200 빈 본문 → `upload_artifact(proxy_run(), path, b"x\n")`는 `None`,
    요청 1개, `method == "PUT"`, `str(url) == f"http://mlflow:5000/api/2.0/mlflow-artifacts/artifacts/1/{RUN_ID}/artifacts/{path}"`, `url.query == b""`, `content == b"x\n"`, `headers["content-type"] == "application/octet-stream"`.
    `artifact_proxy_path(proxy_run(), "summary.json") == f"1/{RUN_ID}/artifacts/summary.json"`, 실험 id `"1234567890123456789"`(19자리)도 통과.
  - `test_untrusted_upload_destinations_are_refused_without_a_request`(parametrize): 처리기가 불리면 실패하게 두고 아래 각각 → `TrackingTransportError`, `operation == UPLOAD_ARTIFACT`, `kind == PERMANENT`, `status is None`, `str(exc) == "MLflow upload_artifact failed: permanent"`, 요청 0개.
    - run id: `"r1"`(URI도 `r1`), `RUN_ID.upper()`(URI도 대문자), 31자.
    - `artifact_uri`: `f"s3://bucket/1/{RUN_ID}/artifacts"`, `f"file:///tmp/1/{RUN_ID}/artifacts"`, `f"mlflow-artifacts://evil:5000/1/{RUN_ID}/artifacts"`, `f"mlflow-artifacts:/1/{RUN_ID}/artifacts/"`, `f"mlflow-artifacts:/1/{RUN_ID}/artifacts/x"`,
      `f"mlflow-artifacts:/abc/{RUN_ID}/artifacts"`, `f"mlflow-artifacts:/12345678901234567890/{RUN_ID}/artifacts"`(20자리), `f"mlflow-artifacts:/1/{'f' * 32}/artifacts"`(다른 run id), `f"mlflow-artifacts:/1/{RUN_ID}/artifacts?x=1"`, `f"mlflow-artifacts:/1/../{RUN_ID}/artifacts"`.
    - `path`: `""`, `"../summary.json"`, `"plots/../summary.json"`, `"/summary.json"`, `"plots//waveform.svg"`, `"summary%2ejson"`, `"summary.json?x=1"`, `"summary.json#x"`, `"plots\\waveform.svg"`, `"Summary.json"`, `"summary.txt"`, `"summary"`.
    - 단언: `str(exc)`에 `RUN_ID`·`"mlflow-artifacts"`·`"evil"`·`path`(빈 문자열 제외) 없음.
  - `test_upload_results_are_classified_as_idempotent`(parametrize): 응답 200 빈 본문·201 `{"x": 1}`·204·200 `b"not json"` → 성공. `httpx.ConnectError`·`ConnectTimeout`·`PoolTimeout`·`ReadTimeout`·`WriteTimeout`·`ReadError`·`WriteError`·`RemoteProtocolError`를 처리기가 던지면 `TRANSIENT`, `status is None`, `__cause__ is None`, `__suppress_context__`.
    408·429·500·503 → `TRANSIENT`와 상태. 301(`Location` 있음)·400·403·404·413 → `PERMANENT`와 상태, 요청 1개(리다이렉트를 따르지 않음). 503 본문 `{"error_code": "TEMPORARILY_UNAVAILABLE", "message": "http://x a@b.c"}` → 문구 `MLflow upload_artifact failed: transient (HTTP 503) TEMPORARILY_UNAVAILABLE`, `message` 원문·URI·`RUN_ID`·경로 없음.
    본문 `{"error_code": "bad-code"}` → `error_code is None`.
  - 094 `tests/test_tracking_rest.py`는 고치지 않고 통과해야 한다(`request()` 분류를 내부 함수로 뽑았다면 특히).
- 커밋: feat(tracking): upload artifact bytes through the trusted MLflow proxy path
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`4dae6f7`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_upload.py`·`tests/test_tracking_rest.py` 134 passed(`--no-cov`), 같은 두 파일로 `rest.py` 194문·44분기 100%, 변경 파일 3개 ruff·format 통과, 게이트 `mypy`(103 소스) 통과, `Any`·`# type: ignore` 없음, 변경 파일 3개(태스크 표와 같음), 트레일러 `Task: 106-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range 76d294e..4dae6f7` rc=0. RED 57 failed → GREEN 134 passed와 전체 VERIFY 1853 passed·100%(TOTAL 6248문·1394분기)는 Codex 보고(`.agent-reports/106-T1.md`·`106-T1-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `Operation.UPLOAD_ARTIFACT`·`ARTIFACT_PROXY_ENDPOINT`·`ARTIFACT_UPLOAD_CONTENT_TYPE`·`artifact_proxy_path`·`upload_artifact` 이름·값이 계약 2절 그대로다. 경로 검증은 run id → `artifact_uri` 모양 → run id 일치 → 경로 형식 순서이고 반환값은 실험 id·Run의 run id·경로만으로 만든다(URI의 스킴·호스트를 쓰지 않음). 보낼 곳은 생성자의 기준 URI(089 `_normalize_uri`가 끝 `/`를 떼고 경로·질의를 거절)뿐이다. `_send`는 기존 분류(연결 계열 `TRANSIENT`, 그 밖 `HTTPError`·5xx는 생성 작업만 `UNKNOWN_OUTCOME`, 408·429 `TRANSIENT`, 나머지 `PERMANENT` + 094 오류 코드, 모두 `from None`)를 그대로 옮겼고, 성공 본문 JSON 검증은 `request()`에만 남았다. 테스트는 104 `ARTIFACT_FILES` 11개 경로 전부 URL·질의 없음·본문·헤더, 19자리 실험 id, 거절 25건(run id 3·URI 10·경로 12) 요청 0개·문구·`status`/`error_code` 없음·민감 값 없음, 결과 21건(성공 4·예외 8·상태 9) 요청 1개·`__cause__`·`__suppress_context__`·503 문구·`bad-code` → `None`을 본다.
    탐침(제품 미수정, `MockTransport`만, 8건 모두 통과): run id·`artifact_uri`·경로 끝 `
`, 아랍 숫자 실험 id, 대문자 스킴, `plots/.svg`, `a/b.json/c.json` 모두 요청 0개로 거절. 실험 id `0`·1024바이트 0x00~0xFF 본문은 바이트 그대로, `content-length: 1024`, 질의 없음, 호스트 `mlflow:5000`.
  - 사소한 점(수용): `mypy tests/test_tracking_upload.py`를 따로 돌리면 22행 `assert client.upload_artifact(...) is None`에 `func-returns-value` 1건이 나온다 — 기본 mypy 대상은 `setlister` 패키지라 게이트 밖이고 태스크 메모가 이 단언을 지정했다. 성공 4건 테스트는 반환값을 따로 단언하지 않지만 첫 테스트가 `None`을 본다.

### T2 전송자가 훅에 리스 갱신을 넘기고 artifact 입력이 없으면 이유를 남겨 멈춘다
- 담당: Codex
- AC: AC-3
- 시작 조건: T1 커밋(Q1 확정됨)
- 테스트: integration — tests/test_tracking_upload_outbox.py::test_hook_renewal_keeps_the_lease_across_a_slow_upload, tests/test_tracking_upload_outbox.py::test_unavailable_artifacts_stop_the_row_with_their_reason, tests/test_tracking_upload_outbox.py::test_lost_lease_inside_the_hook_ends_the_pass, tests/test_tracking_sender.py
- 수정 파일: src/setlister/tracking/outbox.py, src/setlister/tracking/sender.py, tests/tracking_upload_fixtures.py, tests/test_tracking_upload_outbox.py, tests/test_tracking_sender.py
- 메모:
  - contract 3절: `StopReason` 값 셋(outbox.py는 이 enum 말고 바꾸지 않는다), `LeaseRenewal`, `ArtifactUpload` 세 번째 인자, `ArtifactsUnavailableError`, 훅 호출의 콜백, 예외 표 한 줄(`TrackingTransportError` 다음).
  - `tests/test_tracking_sender.py`: 계약 1절 표대로 **훅 함수 두 개의 시그니처와 import 한 줄만** 바꾼다(먼저 sender의 별칭을 바꿔 mypy·테스트 RED를 본다). 본문·단언·`_Setup`은 그대로.
  - 도우미 추가: `OWNER`·`OTHER_OWNER`·`EXPERIMENT`·`FakeClock`·`ArtifactMlflow`(contract 7절, 이 태스크는 식별·`log-batch`·`update`·`set-tag` 경로까지 쓰고 `PUT` 저장은 T3 테스트가 쓴다 — 도우미는 한 번에 만들어도 된다)·`spooled_outbox`.
  - 이 태스크의 훅은 **테스트 안의 가짜 함수**다(업로더는 T3). 행은 `spooled_outbox(tmp_path / "outbox.db", live_full_artifacts())`로 만들고 `OutboxSender(outbox, client, experiment=EXPERIMENT, clock_ms=clock.ms, owner=OWNER, upload_artifacts=hook)`.
  - `test_hook_renewal_keeps_the_lease_across_a_slow_upload`: 훅이 `renew()`를 11번 부르고 매번 전에 `clock.now += 60_000`, 부른 뒤 `snapshot(key).lease_until_ms == clock.now + 120_000` → `run_once() == FINALIZED`, 요청 라벨 끝이 `runs/update`·`runs/set-tag`, 스풀 `None`(105 정리).
    대조: 같은 시계 진행에서 `renew()`를 부르지 않는 훅은 `LEASE_LOST`이고 `runs/update` 요청이 없다(콜백이 필요한 이유).
  - `test_unavailable_artifacts_stop_the_row_with_their_reason`(parametrize: 새 `StopReason` 셋): 훅이 `raise ArtifactsUnavailableError(reason)` → `run_once() == STOPPED`, `snapshot`의 `state == stopped`·`stop_reason == reason.value`·`last_error == reason.value`·`next_attempt_ms is None`·`lease_owner is None`·`attempts`가 호출 전과 같음,
    종료 사건 `pending`, 라벨에 `runs/update`·`runs/set-tag` 없음, `artifact_spool(key)`가 호출 전과 `==`, `caplog`에 `tracking artifacts unavailable: <reason 값>` 한 줄이고 키 없음.
    `requeue(key, now_ms=…)` → `True` → 같은 훅으로 다시 `STOPPED`(같은 이유), 훅을 성공하는 함수로 바꾸면 `FINALIZED`.
  - `test_lost_lease_inside_the_hook_ends_the_pass`: 훅 안에서 `clock.now += 121_000` 뒤 `outbox.claim_next(OTHER_OWNER, now_ms=clock.now)`가 행을 잡고(`None`이면 멈추고 보고) 그다음 `renew()` → `run_once() == LEASE_LOST`, 그 뒤 라벨에 `runs/update` 없음, `snapshot.lease_owner == OTHER_OWNER`·`state == pending`, 스풀 그대로.
  - 099 `tests/test_tracking_sender.py`의 나머지(재전송 표 포함)는 무수정 통과해야 한다.
- 커밋: feat(tracking): pass lease renewal to the artifact hook and stop on unavailable artifacts
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`95e47e1`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_upload_outbox.py`·`tests/test_tracking_sender.py`·`tests/test_tracking_outbox.py` 80 passed(`--no-cov` 대신 `sender.py` 범위 측정), 같은 파일로 `sender.py` 146문·34분기 100%, 변경 파일 5개 ruff·format 통과, 게이트 `mypy`(103 소스) 통과, 추가 줄에 `Any`·`# type: ignore` 없음, 변경 파일 5개(태스크 표와 같음), 트레일러 `Task: 106-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range 3a95e8a..95e47e1` rc=0. RED(별칭 mypy 2건, sender 8 failed, 새 파일 6 failed) → GREEN 36 passed와 전체 VERIFY 1859 passed·100%(TOTAL 6262문·1394분기)는 Codex 보고(`.agent-reports/106-T2.md`·`106-T2-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `StopReason` 값 셋은 계약 3절 그대로이고 outbox.py의 다른 줄은 바뀌지 않았다(가장 긴 값 29자, 열 `String(32)` 안). `LeaseRenewal`·`ArtifactUpload`(세 번째 인자)·`ArtifactsUnavailableError`(`str` = 이유 값, `reason` 속성)가 계약과 같다. 콜백은 099 `renew(claim)` 뒤에 만들어 부를 때마다 `outbox.renew(claim, now_ms=clock)`을 하고 `None`을 돌려준다 — 펜스는 DB의 소유자·만료·`pending`으로 보므로 버린 `Claim`이 문제가 되지 않고, 잃은 리스는 `LeaseLostError`로 콜백 밖 `run_once`까지 나가 `LEASE_LOST`가 된다. 예외 줄은 `TrackingTransportError` 다음·`BatchLimitError` 앞이고 `stop(claim, reason, reason.value)` + 경고 로그 `tracking artifacts unavailable: <값>`(키 없음) → `STOPPED`. 훅 없는 경로는 `if self._upload_artifacts is not None` 밖을 건드리지 않았다. 099 테스트는 훅 함수 두 개의 시그니처와 import 한 줄만 바뀌었다.
    탐침(제품 미수정, 저장소 밖 임시 파일, `MockTransport`·합성 사실만, 5건 모두 통과): 리스를 잃은 뒤 훅이 `ArtifactsUnavailableError`를 던지면 `stop`이 `LeaseLostError`로 `LEASE_LOST`, 행은 `OTHER_OWNER`의 `pending`·`stop_reason` 없음·스풀 그대로. 훅 없음 → `FINALIZED`·`PUT` 0개·스풀 정리(105 그대로). 훅이 받는 `run.artifact_uri`는 가짜의 `mlflow-artifacts:/…`, `renew()`는 `None`. 다른 예외(`RuntimeError(키)`)는 099 그대로 `RETRY_SCHEDULED`·`last_error == "unexpected RuntimeError"`·스풀 보존.
  - 사소한 점(수용): `test_unavailable_artifacts_stop_the_row_with_their_reason`는 메모의 "STOPPED → requeue → 다시 STOPPED → 성공 훅 FINALIZED"를 두 바퀴 반복문으로 적었다(내용 같음). `ArtifactMlflow.on_put`은 처리기 잠금 안에서 저장 전에 불린다 — T3 (b)의 `claim_next`는 처리기를 다시 부르지 않으므로 문제없고, 여섯 번째 `PUT`은 저장된 뒤 리스 상실이 다음 `renew()`에서 드러난다(라벨 6개 단언과 맞음).

### T3 업로더가 스풀 묶음을 매니페스트 마지막으로 올리고 재시도·재시작에 같은 바이트를 낸다
- 담당: Codex
- AC: AC-4, AC-5, AC-6, AC-7, AC-8, AC-9
- 시작 조건: T2 커밋
- 테스트: integration — tests/test_tracking_upload_outbox.py::test_uploader_puts_the_bundle_with_the_manifest_last, tests/test_tracking_upload_outbox.py::test_uploader_refuses_unavailable_spools_without_a_request, tests/test_tracking_upload_outbox.py::test_uploader_stops_at_the_first_failed_put, tests/test_tracking_upload_outbox.py::test_sender_finalizes_after_uploading_the_bundle, tests/test_tracking_upload_outbox.py::test_failed_uploads_replay_identical_bytes, tests/test_tracking_upload_outbox.py::test_unavailable_or_untrusted_artifacts_stop_with_evidence_kept, tests/test_tracking_upload_outbox.py::test_upload_lease_is_renewed_per_put_and_fenced, tests/test_tracking_upload_outbox.py::test_upload_failures_leak_no_identifiers, tests/test_tracking_upload_outbox.py::test_uploader_module_imports_only_allowed_modules
- 수정 파일: src/setlister/tracking/uploader.py, tests/tracking_upload_fixtures.py, tests/test_tracking_upload_outbox.py
- 메모:
  - contract 4절: `MANIFEST_PATH`, `SpoolArtifactUploader`(상태 표 → 정렬 → `renew()` + `upload_artifact` 반복, 예외 미포착, 로그 없음). 도우미 `bundle_files` 추가.
  - 공통 준비: `spooled_outbox` + `ArtifactMlflow` + `recording_client` 상당(`ArtifactMlflow.handler`) + `FakeClock` + `OutboxSender(..., upload_artifacts=SpoolArtifactUploader(outbox, client))`. 직접 호출 테스트의 `MlflowRun`은 `proxy_run()`(가짜의 run id와 같게)·`renew`는 호출 횟수를 세는 함수.
  - `test_uploader_puts_the_bundle_with_the_manifest_last`(parametrize: 104 합성 사실 셋): 직접 호출 → 라벨이 `PUT <ARTIFACT_FILES 앞 열 개 순서>` 다음 `PUT manifest.json`, `renew` 11번이고 각 `PUT` 직전(호출 기록 순서로 확인), `store == bundle_files(facts)`. 스풀은 호출 전과 같다(업로더는 지우지 않음).
  - `test_uploader_refuses_unavailable_spools_without_a_request`(parametrize): 스풀 없이 넣은 행(`spool=False`) → `ARTIFACTS_ABSENT`; 원시 SQL로 `artifact_schema_version='2'` → `ARTIFACTS_UNSUPPORTED_VERSION`; 원시 SQL로 `body` 한 글자 변조 → `ARTIFACTS_CORRUPT` 각각 `ArtifactsUnavailableError.reason`, 요청 0개, `renew` 0번, 스풀 `table_dump` 불변.
  - `test_uploader_stops_at_the_first_failed_put`(parametrize k = 1, 6, 11): k번째 `PUT`에 503(또는 k=6에서 `httpx.ConnectError`)을 주입 → 그 `TrackingTransportError`가 그대로 나오고 `PUT` 라벨이 정확히 k개, k < 11이면 `"manifest.json" not in store`.
  - `test_sender_finalizes_after_uploading_the_bundle`(parametrize: 사실 셋): `drain(limit=5)` → `FINALIZED` 포함, 라벨 순서 = 식별(`experiments/get-by-name`(404)·`experiments/create`·`runs/search`·`runs/create` — 094 `get_or_create_experiment`와 099 식별 순서 그대로) → 종료 `runs/log-batch` 묶음들 → `PUT` 11개(매니페스트 마지막) → `runs/update` → `runs/set-tag`,
    `store == bundle_files(facts)`, `artifact_spool(key) is None`, `snapshot.state == finalized`.
  - `test_failed_uploads_replay_identical_bytes`: (a) 다섯 번째 `PUT` 503 → `RETRY_SCHEDULED`, `"manifest.json" not in store`, 종료 사건 `pending`, 스풀 그대로 → `clock.now = next_attempt_ms` → `FINALIZED`, 같은 경로의 두 시도 `PUT` 본문이 바이트 같음.
    (b) 첫 시도 실패 뒤 엔진 `dispose()` → 같은 파일로 새 엔진·새 `TrackingOutbox`·새 전송자·새 업로더 → `FINALIZED`, `store == bundle_files(facts)`. (c) `PUT summary.json` 403 → `STOPPED`, `stop_reason == "permanent"`, `last_error == "MLflow upload_artifact failed: permanent (HTTP 403)"`, 스풀 그대로 → `requeue` → `FINALIZED`.
  - `test_unavailable_or_untrusted_artifacts_stop_with_evidence_kept`(parametrize 여섯): 스풀 없음·버전 `'2'`·본문 변조 → `STOPPED`·이유별 `stop_reason`; `ArtifactMlflow.artifact_uri`를 `s3://bucket/1/<rid>/artifacts`·`mlflow-artifacts://evil:5000/1/<rid>/artifacts`·`mlflow-artifacts:/1/<다른 32 hex>/artifacts`로 → `STOPPED`·`stop_reason == "permanent"`·`last_error == "MLflow upload_artifact failed: permanent"`.
    모두 `PUT`·`runs/update`·`runs/set-tag` 라벨 0개, events·스풀 `table_dump`가 멈추기 전과 같고 runs 행은 `state`·`stop_reason`·`next_attempt_ms`·`last_error`·`lease_owner`·`lease_until_ms`·`updated_ms`·`attempts`(permanent는 +1) 말고 같다.
    `requeue` → 다시 `drain` → 같은 이유로 `STOPPED`. 본문 변조 경우만: 원시 SQL로 원래 `body`를 되돌린 뒤 `requeue` → `FINALIZED`, `store == bundle_files(facts)`(수동 복구 경로).
  - `test_upload_lease_is_renewed_per_put_and_fenced`: (a) `on_put`이 매번 `clock.now += 60_000` → `FINALIZED`. (b) 여섯 번째 `PUT`의 `on_put`에서 `clock.now += 121_000` 뒤 `outbox.claim_next(OTHER_OWNER, …)` → 첫 전송자 `LEASE_LOST`, 그 뒤 `PUT` 라벨이 6개에서 멈추고 `runs/update` 없음, `lease_owner == OTHER_OWNER`.
    `on_put`을 지우고 `OTHER_OWNER` 전송자로 리스 만료 뒤 `run_once` → `FINALIZED`, `store == bundle_files(facts)`.
  - `test_upload_failures_leak_no_identifiers`: 위 실패 경우들(503·403·ConnectError·세 상태·경로 거절)을 한 번씩 돌린 뒤 모은 `caplog.text`·`last_error`·예외 문구에 분석 키·가짜 run id·`ARTIFACT_FILES` 경로 11개·`"mlflow-artifacts"`·`"s3://"`·`BASE_URI`·`"evil"`·묶음 파일 본문 앞 16바이트 디코드 문자열이 하나도 없다.
  - `test_uploader_module_imports_only_allowed_modules`: `ast`로 `uploader.py` import가 계약 1절 목록과 같다(`httpx`·`logging`·다른 `setlister.*` 없음). `spool.py`·`recorder.py`는 이 태스크에서 바뀌지 않는다(`git diff` 대상 아님 — 검토가 확인).
- 커밋: feat(tracking): upload the spooled artifact bundle with the manifest last
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`505a0fa`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_upload_outbox.py`·`tests/test_tracking_upload.py`·`tests/test_tracking_sender.py` 126 passed, 같은 파일로 `uploader.py` 22문·8분기 100%·`sender.py` 146문·34분기 100%, 변경 파일 3개 ruff·format 통과, 게이트 `mypy`(104 소스) 통과, `uploader.py`에 `Any`·`# type: ignore` 없음, 변경 파일 3개(태스크 표와 같음), `spool.py`·`recorder.py`·`api/main.py`는 `3658142..HEAD` 무변경, 트레일러 `Task: 106-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range 43926d1..505a0fa` rc=0. RED 33 failed(T2 6 passed) → GREEN 39 passed와 전체 VERIFY 1892 passed·100%(TOTAL 6284문·1402분기)는 Codex 보고(`.agent-reports/106-T3.md`·`106-T3-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `uploader.py`는 계약 4절 그대로다 — 스풀 읽기 → `ABSENT`·`UNSUPPORTED_VERSION`·`CORRUPT`면 요청 전에 이유별 `ArtifactsUnavailableError` → 안정 정렬(`manifest.json` 마지막) → 파일마다 `renew()` 다음 `upload_artifact`, 예외 미포착·로그 없음·스풀 쓰기/삭제 없음. import는 계약 1절 여덟 이름뿐이고 테스트가 `ast`로 같음을 본다. 테스트는 AC-4(사실 셋, `renew`/`PUT` 교차 11쌍, 저장소 == `bundle_files`, 스풀 불변, 세 상태 요청 0개·`renew` 0번, k=1·6·11 첫 실패에서 끊김), AC-5(식별 → `log-batch` → `PUT` 11개 → `update` → `set-tag`, 스풀 삭제), AC-6(503 재시도·재시작·403 `requeue`, 앞 k개 경로·본문 바이트 같음), AC-7(여섯 경우 `PUT`·`update`·`set-tag` 0개, runs 멈춤 열 외·events·스풀 `table_dump` 불변, 두 번째 `drain`도 같은 이유, 변조 복구 → `FINALIZED`), AC-8(`PUT`마다 60초 → `FINALIZED`, 여섯 번째에서 탈취 → `LEASE_LOST`·`PUT` 6개에서 멈춤 → 다른 소유자가 같은 바이트로 마침), AC-9(실패 9경우의 `caplog`·`last_error`·예외 문구에 키·run id·경로 11개·URI·`BASE_URI`·`evil`·본문 앞 16바이트 없음)를 본다.
    탐침(제품 미수정, 저장소 밖 임시 파일, `MockTransport`·합성 사실만, 4건 모두 통과): 104 빌더 순서가 `ARTIFACT_FILES`와 같고 매니페스트가 이미 마지막(정렬은 안전장치). 첫 `renew()`가 `LeaseLostError`면 요청 0개로 그대로 나감. 첫 `PUT` 503 지속 → 48번 뒤 `stopped/attempts_exhausted`, 스풀 보존·매니페스트 없음·`setlister` 로그에 키·URI·경로 없음, `requeue` 뒤 같은 묶음으로 `FINALIZED`. 실제 전송 `PUT` 11개 모두 호스트 `mlflow:5000`·질의 없음·`application/octet-stream`.
  - 사소한 점(수용): `test_upload_failures_leak_no_identifiers`는 기본 `caplog` 수준(WARNING)을 본다. httpx 자체 로거는 INFO에서 요청 URL(run id·경로 포함)을 남긴다 — 094부터 모든 요청에 같은 동작이고 T3 범위 밖이지만, 앱에서 켤 때(G-Z5·Dev) `httpx` 로거 수준을 WARNING 이상으로 두는지 확인할 거리다. 탈취 대조의 다른 소유자 마무리는 `drain` 대신 `run_once` 하나로 본다(내용 같음).

### T4 수명주기가 선택 인자로만 업로더를 연결하고 앱은 끈 채로 둔다
- 담당: Codex
- AC: AC-10
- 시작 조건: T3 커밋
- 테스트: integration — tests/test_tracking_upload_outbox.py::test_runtime_wires_the_uploader_only_when_asked, tests/test_tracking_upload_outbox.py::test_app_lifespan_keeps_artifact_uploads_off (+ 101 `test_tracking_lifecycle`·`test_tracking_lifespan` 무수정 통과)
- 수정 파일: src/setlister/tracking/lifecycle.py, tests/test_tracking_upload_outbox.py
- 메모:
  - contract 5절: `upload_artifacts` 인자를 `artifact_uploads: bool = False`로 바꾸고 단계 5에서 `SpoolArtifactUploader(outbox, client)`를 만든다. `ArtifactUpload` import 제거.
  - `test_runtime_wires_the_uploader_only_when_asked`(parametrize `artifact_uploads` True/False): 환경 `{"SETLISTER_TRACKING_URI": BASE_URI, "SETLISTER_TRACKING_SALT": "s" * 32, "SETLISTER_TRACKING_OUTBOX_PATH": str(tmp_path / "t" / "outbox.db")}`(디렉터리는 테스트가 만든다), `data_root=tmp_path / "audio"`,
    `transport=httpx.MockTransport(fake.handler)`, `clock_ms=FakeClock(…).ms`, `interval_seconds=0.01` → `runtime.recorder.analysis_finished(…, artifacts=live_full_artifacts())`이 `True`
    (인자는 105 `tests/test_tracking_spool_outbox.py`의 `_finish`와 같은 방식 — `opening_and_terminal(facts)`의 `tags`·`outcome`·`record`·`run_kind`, 시각은 `datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=…)`. 이 파일에 같은 도우미를 따로 둔다)
    → `runtime.start()` → `fake.completed.wait(10)` → `runtime.close()`.
    True: `PUT` 11개(매니페스트 마지막) 뒤 `runs/update`, `store`가 기록기 salt 키로 만든 묶음(`build_artifact_bundle(facts.model_copy(update={"analysis_key": key}))`)과 같다. False: `PUT` 0개, `runs/update`·`set-tag` 있음, 스풀 `None`(101 동작 그대로 — G-Z5가 닫혀 있어야 하는 이유).
  - `test_app_lifespan_keeps_artifact_uploads_off`: `Path("src/setlister/api/main.py")`(저장소 루트 기준, `Path(__file__)`로 찾음)의 `ast`에서 `open_tracking_runtime` 호출에 `artifact_uploads` 키워드가 없다.
  - 101 `tests/test_tracking_lifecycle.py`·`tests/test_tracking_lifespan.py`는 고치지 않고 통과해야 한다.
- 커밋: feat(tracking): wire the spool uploader behind an opt-in runtime flag
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`42df923`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_upload_outbox.py`·`tests/test_tracking_lifecycle.py`·`tests/test_tracking_lifespan.py` 76 passed, 같은 파일로 `lifecycle.py` 147문·40분기 100%·`uploader.py` 22문·8분기 100%, 변경 파일 2개 ruff·format 통과, 게이트 `mypy`(104 소스) 통과, `lifecycle.py`·추가 테스트 줄에 `Any`·`# type: ignore`·`sleep` 없음, 변경 파일 2개(태스크 표와 같음), `api/`·`spool.py`·`recorder.py`·101 `test_tracking_lifecycle.py`·`test_tracking_lifespan.py`는 `3658142..HEAD` 무변경, 트레일러 `Task: 106-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range 5c2a6ef..42df923` rc=0. RED(True만 `TypeError`, 기본값·앱 확인 2건 통과) → GREEN 3 passed와 전체 VERIFY 1895 passed·100%(TOTAL 6286문·1402분기)는 Codex 보고(`.agent-reports/106-T4.md`·`106-T4-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `lifecycle.py`는 계약 5절 그대로다 — 인자 `artifact_uploads: bool = False`(자리·기본값 같음), `ArtifactUpload` import 제거·`SpoolArtifactUploader` import 추가, 단계 5의 같은 `try` 안에서 `SpoolArtifactUploader(outbox, client) if artifact_uploads else None` → `OutboxSender(..., upload_artifacts=upload)`. 다른 단계·예외·정리(`http.close()`·`engine.dispose()`)·로그는 그대로다. `api/main.py`는 `open_tracking_runtime(os.environ, data_root=pipeline.DATA_ROOT)` 그대로이고 저장소에서 `artifact_uploads`를 넘기는 곳은 T4 테스트뿐이다(**G-Z5 닫힘**). 테스트는 AC-10(True: `PUT` 11개·매니페스트 마지막·바로 뒤 `runs/update`→`set-tag`, `store` == 기록기 salt 키 묶음; False는 인자 생략으로 기본값을 보고 `PUT` 0개; 두 경우 다시 연 DB에서 `finalized`·스풀 `None`; `main.py` `ast`에 `artifact_uploads` 키워드 없음)를 본다.
    탐침(제품 미수정, 저장소 밖 임시 파일, `MockTransport`만, 7건 모두 통과): True면 업로더가 `SpoolArtifactUploader`이고 전송자·기록기와 **같은 `TrackingOutbox`**, 전송자와 **같은 `MlflowRestClient`**를 쓴다. False·인자 생략이면 훅 `None`. 세 경우 `close()` 참. 추적 설정이 없으면 `artifact_uploads=True`여도 `None`(꺼짐 유지).
  - 사소한 점(수용): `test_app_lifespan_keeps_artifact_uploads_off`는 이름 호출(`open_tracking_runtime(...)`)의 키워드만 본다 — 속성 호출(`lifecycle.open_tracking_runtime`)이나 `**kwargs` 전개는 잡지 않는다. 지금 `main.py`는 이름 import·이름 호출 하나뿐이라 충분하고, spec-verify의 G-Z5 확인(`api/main.py` 무변경)이 보완한다.

## 끝난 뒤

- spec-verify(Claude): 전체 VERIFY, AC ↔ 테스트 대조, 계약 대조(`rest.py`·`sender.py`·`uploader.py`·`lifecycle.py`·`outbox.py` `StopReason`), **G-Z5 유지 확인**(`api/main.py` 무변경, `artifacts=` 호출 없음).
- 그 뒤 L1(계약 9절)은 총괄 승인으로 따로 한다. Z2·`main.py` 켜기는 G-Z5 조건이 모두 참일 때 총괄이 배정한다.
