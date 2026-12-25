---
id: "106"
title: MLflow artifact 업로드 v1 (스풀 → 신뢰 프록시 PUT, 매니페스트 마지막, 필수 artifact 없으면 복구 가능한 멈춤)
status: Done           # 2026-12-23 설계·Q1·Q2 확정, T1~T4 구현, 같은 날 spec-verify 통과(검증 기록). 2026-12-24 C2 사용자 결정(보존·수동 재시도만). G-Z5는 닫힌 채
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099", "101", "102", "104", "105"]
---

# 106 MLflow artifact 업로드 v1 (Z5-Upload)

> 작성 기준: A 워크트리 `feature/mlflow-service-tracking`, HEAD `3658142`(105 T1~T6 구현·spec-verify `Done`).
> 정의 출처: 핸드오프 A절(비동기 전송·타임아웃·영속 재시도·재시작 복구·중복 방지, MLflow 장애가 분석·오디오 삭제를 막지 않음, artifact 목록, 원본·URL·이메일·인증 정보·메모 제외),
> D절(가창 점수·비율 정의는 D 소유 — 업로드는 내용을 바꾸지 않음), E절(정답 없는 정확도는 평가 불가 — `summary.json`의 평가 상태를 그대로 올림),
> 089 contract 6절(artifact 목록·금지 필드), 094 contract 2·3·7절(요청 기반·결과 분류·프록시 경로), 099 contract 4·5·6절(리스·펜싱, 멈춤·`requeue`, `ArtifactUpload` 훅 순서·재전송 표),
> 101 contract 3·7절(`open_tracking_runtime`·G-Z5), 102 contract 8절, 104 contract 9·11절(묶음·`manifest.json`·출력 검사·업로드 순서), 105 contract 6·9절과 spec **후속 F1**(`absent`·`unsupported_version`·`corrupt`에서 성공·`finalize` 금지),
> 094 Y1 로컬 확인 보고(`../qa/.agent-reports/orca-handoff/Y1-local.md`, `mlflow-probe.py`·`mlflow-probe.log` — `artifact_uri` = `mlflow-artifacts:/<exp>/<run>/artifacts`, 그 뒤 경로를
> `/api/2.0/mlflow-artifacts/artifacts/`에 붙인 `PUT`(`application/octet-stream`) 200 빈 본문, GET 같은 바이트, 같은 파일 재전송·덮어쓰기 확인, Dev 1 GiB 미입증, **업로더 통합 전까지 G-Z5 유지**).
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·다른 스펙 문서는 바꾸지 않았다.

## 배경

105로 종료 시점 사실이 outbox에 스풀로 남고, `load_artifact_bundle(outbox, key)`가 재시작·재시도 뒤에도 같은 묶음(`ready`) 또는 세 상태(`absent`·`unsupported_version`·`corrupt`)를 돌려준다.
그러나 그 묶음을 **MLflow로 올리는 코드가 없다**.

- 전송자(`src/setlister/tracking/sender.py`)는 종료 사건에서 `log_batch` 뒤 `upload_artifacts(key, MlflowRun)`을 부르고, 그다음 `update_run`·`set_tag(finalized)`·`finalize`를 한다(099 6절).
  지금은 `upload_artifacts=None`이라 artifact 없이 `finalized`가 되고, `finalize`가 스풀을 지운다(105 4절). 그래서 Z2가 `artifacts=`를 넘기지 못한다(105 계약 9절, 101 G-Z5).
- REST 클라이언트(`rest.py`)는 `/api/2.0/mlflow/` JSON 요청만 보낸다. Y1이 확인한 프록시 업로드는 다른 접두사(`/api/2.0/mlflow-artifacts/artifacts/`)의 **바이트 `PUT`**이고 응답 본문이 비어 있어 지금 `request()`로는 성공도 JSON 검증 실패(`PERMANENT`)가 된다.
- 묶음은 11개 파일이고 요청 하나의 타임아웃은 최대 30초(089 설정)다. 전송자는 훅 직전에 리스를 한 번만 갱신하므로 11번의 `PUT`이 리스 120초를 넘길 수 있다. 훅은 `Claim`을 모르니 스스로 갱신할 수 없다.
- 105 후속 **F1**: 필수 artifact가 없을 때(`absent`·`unsupported_version`·`corrupt`) Run을 끝내거나 자동 성공으로 보는 처리는 승인되지 않았다. 지금 훅이 아무 예외나 던지면 099 "그 밖의 예외 = 일시 실패"로 48번 재시도한 뒤 `attempts_exhausted`로 멈춰 원인이 흐려진다.

106은 **업로더를 만들고 전송자·수명주기에 연결할 자리까지** 만든다. 앱(`api/main.py`)은 여전히 업로더를 켜지 않고 Z2도 연결하지 않으므로 **G-Z5는 닫힌 채로 남는다.**

## 범위와 완료 조건

T1~T4로 끝난다. 바꾸는 제품 파일은 `src/setlister/tracking/rest.py`(업로드 요청·경로 검증), `src/setlister/tracking/outbox.py`(`StopReason` 값 세 개),
`src/setlister/tracking/sender.py`(훅 인자 `renew`, `ArtifactsUnavailableError` 멈춤), 새 모듈 `src/setlister/tracking/uploader.py`(스풀 → `PUT`), `src/setlister/tracking/lifecycle.py`(선택 인자 `artifact_uploads`) 다섯 개다.
테스트는 새 파일 `tests/test_tracking_upload.py`(unit)·`tests/test_tracking_upload_outbox.py`(integration)·도우미 `tests/tracking_upload_fixtures.py`, 그리고 099 테스트 `tests/test_tracking_sender.py`의 **기존 훅 함수 두 개의 시그니처**만 고친다(T2, 계약 1절 표).
합성 사실(104·105 도우미, import만), `tmp_path`의 임시 outbox 파일, `httpx.MockTransport` 가짜 MLflow만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.

바꾸지 않는 것: `spool.py`·`recorder.py`·`payload.py`·`artifacts.py`·`batch.py`·`keys.py`·`config.py`, 앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`),
outbox 스키마(`OUTBOX_SCHEMA_VERSION = 2` 그대로 — `stop_reason`은 이미 `String(32)` 자유 문자열), 102·104·105 도우미, `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·배포 설정·`docs/`·`specs/README.md`, 다른 스펙 문서.

**106이 끝나도 101 G-Z5는 열리지 않는다.** `api/main.py`는 `artifact_uploads`를 넘기지 않고(기본 `False` → 훅 없음, 101과 같은 동작), 앱 어디에서도 `artifacts=`를 넘기지 않는다(Z2 미연결).
G-Z5를 여는 조건은 계약 9절과 아래 "후속 조건" C1~C3(로컬 MLflow 관문 L1 통과 + Z6 폐기 방침 사용자 결정 + Z2·`main.py`를 한 변경으로 켬)이다.

## 사용자 스토리

- 운영자로서 분석이 끝나면 MLflow Run에 요약·설정·구간·트랙·음량·히스토그램·그래프·리포트가 함께 남길 원한다. MLflow가 며칠 내려가 있다가 살아나도, 그 사이 앱이 재시작돼도 같은 파일이 올라가길 원한다.
- 운영자로서 업로드가 중간에 끊긴 Run을 "다 올라간 Run"으로 착각하지 않길 원한다 — 매니페스트가 있으면 나머지 열 개가 모두 같은 바이트로 있다.
- 운영자로서 artifact 입력이 없거나 읽을 수 없는 Run이 조용히 "성공"으로 끝나거나 48번 헛재시도하지 않고, **이유가 적힌 멈춤**으로 남아 증거(행·사건·스풀)를 보존한 채 고친 뒤 `requeue`로 다시 보낼 수 있길 원한다.
- 운영자로서 MLflow가 알려 준 `artifact_uri`가 이상하면(다른 저장소·다른 호스트·다른 Run) 아무 데도 보내지 않고 멈추길 원한다.
- 사용자로서 업로드되는 파일·오류·로그에 내 영상 제목·URL·이메일·메모·곡명이 없길 원한다.

## 요구사항

- R1 (FR-15, NFR-04). 업로드 요청은 설정된 MLflow 기준 URI(089 `TrackingConfig.uri`)의 `/api/2.0/mlflow-artifacts/artifacts/<exp>/<run>/artifacts/<path>`로만 간다.
  `artifact_uri`는 `mlflow-artifacts:/<숫자 실험 id>/<32자 소문자 hex run id>/artifacts`와 정확히 같아야 하고 run id가 Run과 같아야 하며, `<path>`는 104 artifact 경로 형식이어야 한다. 어기면 **요청 없이** `PERMANENT`다. URI 안의 호스트·스킴을 따라가지 않는다.
- R2 (FR-15). 업로드는 `PUT`, 본문은 파일 바이트 그대로, `Content-Type: application/octet-stream`(Y1 확인값), 리다이렉트를 따르지 않고 089 타임아웃(≤ 30초)을 쓴다. 결과는 094 3절 **멱등 작업** 분류를 따르고, 2xx는 본문을 읽지 않고 성공이다.
- R3 (FR-15). `ready` 묶음은 `manifest.json`을 **마지막에**, 나머지 열 개는 묶음 순서대로 올린다. 각 `PUT` 직전에 리스를 갱신한다. 실패는 그대로 올려 099 재시도 규칙을 탄다(매니페스트 전 실패면 매니페스트를 올리지 않는다).
- R4 (FR-15). 재시도·재시작 뒤에도 같은 경로에 같은 바이트를 다시 올린다(105 R5·104 R6, Y1 덮어쓰기). 실패 없는 업로드와 논리 최종 상태(경로 → 바이트)가 같다.
- R5 (FR-15, 105 F1). 스풀이 `absent`·`unsupported_version`·`corrupt`이면 **요청 없이** 행을 이유별 `StopReason`(`artifacts_absent`·`artifacts_unsupported_version`·`artifacts_corrupt`)으로 멈춘다.
  `update_run`·`set_tag(finalized)`·`finalize`를 하지 않고, 행·사건·스풀을 바꾸지 않으며(멈춤 표시 외), 099 `requeue`로 다시 보낼 수 있다. 자동 성공·artifact 없는 `finalize`는 없다.
- R6 (FR-15). 전송자는 훅에 리스 갱신 콜백을 넘긴다. 콜백이 리스를 잃으면 `LeaseLostError`로 패스를 끝내고(`LEASE_LOST`) 이후 쓰기·요청을 하지 않는다.
- R7 (NFR-04, NFR-10). 업로드 오류 문구는 094 고정 형식(`MLflow upload_artifact failed: <kind>`[` (HTTP n)`][` CODE`])이고, 오류·로그·`last_error`에 분석 키·run id·경로·URI·본문이 없다. 업로드하는 바이트는 104 출력 검사를 통과한 묶음 그대로다.
- R8 (FR-15). 수명주기는 `artifact_uploads=True`일 때만 업로더를 전송자에 넘긴다. 기본값 `False`는 101과 같은 동작이고 `api/main.py`는 바뀌지 않는다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 기준 URI `http://mlflow:5000`과 Y1 모양의 Run / When `upload_artifact(run, "plots/waveform.svg", data)` / Then 요청 하나가 `PUT http://mlflow:5000/api/2.0/mlflow-artifacts/artifacts/1/<rid>/artifacts/plots/waveform.svg`, 질의 없음, 본문 `data` 그대로, `Content-Type: application/octet-stream`이다. 계약 2절 표의 거절 입력(스킴·호스트·실험·run id 불일치·`..`·인코딩·질의·경로 형식) 각각은 요청 0개로 `TrackingTransportError(UPLOAD_ARTIFACT, PERMANENT)`, 문구 `MLflow upload_artifact failed: permanent`이다 | R1, R2 | unit |
| AC-2 | Given 가짜 응답 / When 업로드하면 / Then 200 빈 본문·201 JSON·204·200 JSON 아님은 성공, 연결 오류·읽기·쓰기 시간 초과·408·429·500·503은 `TRANSIENT`, 301·400·403·404·413은 `PERMANENT`(오류 코드는 094 규칙으로만)이고 문구에 URI·경로·본문·run id가 없으며 예외는 `from None`이다 | R2, R7 | unit |
| AC-3 | Given 종료 사건이 있는 행과 가짜 훅 / When 전송자가 훅을 부르면 / Then 훅이 받은 콜백을 부를 때마다 행 `lease_until_ms`가 `now + 120000`이 된다(시계를 매번 60초 넘겨도 `FINALIZED`). 훅이 `ArtifactsUnavailableError(reason)`을 던지면 `STOPPED`, `stop_reason = reason`, `last_error = reason.value`, 종료 사건 `pending`, `update_run`·`set_tag` 요청 0개, 스풀 그대로다. 콜백 중 리스를 잃으면 `LEASE_LOST`이고 그 뒤 요청이 없다. 099 기존 전송자 테스트는 훅 시그니처 두 곳 말고는 무수정 통과한다 | R5, R6 | integration |
| AC-4 | Given 세 합성 사실을 스풀과 함께 넣은 outbox와 가짜 MLflow / When 업로더를 직접 부르면 / Then `PUT` 11개가 묶음의 앞 열 개 순서 다음 `manifest.json`이고, 각 `PUT` 직전에 콜백이 한 번씩(11번) 불리며, 가짜 저장소의 경로 → 바이트가 `build_artifact_bundle(facts)`와 같다. 스풀 없음·버전 `"2"`·본문 변조는 요청 0개로 각각 `artifacts_absent`·`artifacts_unsupported_version`·`artifacts_corrupt`의 `ArtifactsUnavailableError`이고 스풀이 그대로다. k번째 `PUT`이 실패하면 그 예외가 그대로 나오고 그 뒤 `PUT`·매니페스트가 없다 | R3, R5 | integration |
| AC-5 | Given 전송자 + 업로더 + 가짜 MLflow / When `drain` / Then 요청 순서가 식별 → 종료 `log-batch` → `PUT` 11개(매니페스트 마지막) → `runs/update` → `set-tag finalized`이고 `FINALIZED`, 스풀이 지워지며 저장소가 원래 사실의 묶음과 같다 | R3, R4 | integration |
| AC-6 | Given AC-5 상태 / When k번째 `PUT`이 503이면 `RETRY_SCHEDULED`·매니페스트 없음·스풀·사건 그대로, 다음 시각에 다시 돌리면 `FINALIZED`이고 두 시도의 같은 경로 본문이 같다. 엔진을 닫고 새 엔진·새 전송자로 이어도 같은 바이트다. 403이면 `stopped/permanent`·스풀 보존, `requeue` 뒤 `FINALIZED` / Then 최종 저장소는 실패 없는 경우와 같다 | R2, R4 | integration |
| AC-7 | Given 스풀 없음·버전 `"2"`·본문 변조 행과, `artifact_uri`가 `s3://…`·`mlflow-artifacts://evil:5000/…`·다른 run id인 Run / When `drain` / Then 앞 셋은 `STOPPED`·이유별 `stop_reason`, 뒤 셋은 `stopped/permanent`이고 모두 `PUT`·`runs/update`·`set-tag` 0개, runs 행(멈춤 열 외)·events·스풀 `table_dump`가 이전과 같다. `requeue` 뒤 다시 돌리면 같은 이유로 다시 멈춘다. 변조 본문을 원래 행으로 되돌린 뒤 `requeue`하면 `FINALIZED`다 | R1, R5 | integration |
| AC-8 | Given 각 `PUT`마다 시계가 60초 가는 가짜 MLflow / When `drain`이면 `FINALIZED`이고, 여섯 번째 `PUT` 안에서 시계를 121초 넘기고 다른 소유자가 행을 잡으면 / Then 첫 전송자는 `LEASE_LOST`, 그 뒤 `PUT`·`runs/update`가 없고 행은 다른 소유자의 `pending`이다. 그 소유자가 이어 돌리면 같은 바이트로 `FINALIZED`다 | R4, R6 | integration |
| AC-9 | Given AC-5~AC-8의 모든 경우 / When 로그(`caplog`)와 `last_error`·예외 문구를 모으면 / Then 분석 키·run id·artifact 경로·`artifact_uri`·기준 URI·파일 본문 조각이 하나도 없다. `uploader.py`는 계약 1절 허용 import만 쓰고 `recorder.py`·`spool.py`는 바뀌지 않는다 | R7 | integration |
| AC-10 | Given 추적 설정과 가짜 MLflow / When `open_tracking_runtime(..., artifact_uploads=True)`로 열어 기록기로 사실과 함께 종료를 넣고 전송 스레드를 돌리면 `PUT` 11개 뒤 `FINALIZED`, 기본값으로 열면 `PUT` 0개로 101처럼 `FINALIZED`(스풀 삭제) / Then `api/main.py`는 `artifact_uploads`를 넘기지 않는다 | R8 | integration |

## 계약

[contract.md](contract.md).

## 데이터 변경

앱 DB(`docs/erd.md`) 변경 없음. outbox 스키마 변경 없음(`user_version` 2 그대로). `tracking_outbox_runs.stop_reason`(`String(32)`)에 새 값 세 개가 들어갈 수 있다(가장 긴 `artifacts_unsupported_version` 29자).
되돌림(105 코드로 내림) 시 105 코드는 `stop_reason`을 문자열로 읽으므로(`OutboxRow.stop_reason: str | None`) 그대로 열리고 `requeue`도 된다.

## 범위 밖

- **파이프라인 연결(Z2)**: ORM → `ArtifactFacts`, `analysis_finished(artifacts=...)`, `api/main.py`의 `artifact_uploads=True`. G-Z5 전 Dev 비활성.
- **로컬 MLflow 관문(L1)**: 실제 MLflow 컨테이너로 106 업로더를 확인하는 단계(계약 9절). 총괄 승인 뒤 별도 실행 — 106 태스크가 아니다.
- **Dev**: 배포·Compose·실제 MLflow·실제 데이터·소급 등록·메모리 1 GiB 정상 상태 확인(G-Z6).
- `artifacts_absent`·`artifacts_corrupt` 행의 운영 정리(조회·폐기·"artifact 없이 끝내기") CLI(Z6, 후속 조건 C2·105 F3). `MlflowRun` 상태를 `FAILED`·`KILLED`로 바꾸는 처리.
- 업로드 바이트 상한·청크 업로드·병렬 업로드. MLflow 다운로드·검증 GET(L1에서만).

## 결정 기록

- 2026-12-23 설계: 업로드는 `rest.py`의 새 메서드 `upload_artifact(run, path, data)`가 한다. `request()`(`/api/2.0/mlflow/` JSON, 2xx 본문 JSON 검증)를 쓰지 않는다 — Y1의 성공 응답이 빈 본문이라 그대로면 `PERMANENT`가 된다.
  결과 분류는 `request()`와 같은 표의 멱등 열(094 3절)이다. 같은 경로 `PUT`은 덮어쓰기라 다시 보내도 결과가 같고(Y1), 생성 작업처럼 "반영 여부 모름"이 해가 되지 않는다.
- 2026-12-23 설계: **신뢰 경로** — 보낼 곳은 설정의 기준 URI뿐이다. `artifact_uri`는 서버가 준 값이라 그 안의 스킴·호스트를 따라가면 설정 밖으로 데이터가 나갈 수 있다. 그래서 `mlflow-artifacts:/`(권한부 없는 한 슬래시) 뒤가
  정확히 `<숫자>/<32 hex>/artifacts`이고 run id가 Run과 같을 때만 그 뒤 경로를 쓴다(Y1 `mlflow-probe.py`와 같은 규칙). `s3://`·`file:`·`mlflow-artifacts://host` 등 직접 저장소 모드는 v1에서 지원하지 않는다(설정 오류 → `PERMANENT` 멈춤, `requeue`로 재시도).
  경로는 104 `ARTIFACT_FILES` 모양 정규식으로 다시 본다(`..`·`%`·`?`·`#`·`\`·대문자 거절). 퍼센트 인코딩이 필요 없는 문자만 허용한다.
- 2026-12-23 설계: `Content-Type`은 Y1이 확인한 `application/octet-stream` 하나로 고정한다. 파일별 형식(`image/svg+xml` 등)은 매니페스트에 이미 있다. 서버가 GET에 어떤 형식을 붙이는지는 L1에서 본다.
- 2026-12-23 설계: **매니페스트 마지막** — 업로더는 묶음 파일 중 `manifest.json`이 아닌 것을 묶음 순서대로, 그다음 `manifest.json`을 올린다(묶음 순서에 기대지 않는 정렬). 매니페스트에는 앞 열 개의 `sha256`·크기가 있으므로
  "매니페스트가 있으면 나머지가 같은 바이트로 있다"가 성립한다. 재시도는 같은 바이트를 덮어쓰므로 이전 시도의 매니페스트도 계속 맞다.
- 2026-12-23 설계: **리스** — 요청 하나 ≤ 30초 × 11 = 330초 > 리스 120초. 훅이 `Claim`을 모르므로 전송자가 **갱신 콜백**(`LeaseRenewal = Callable[[], None]`)을 세 번째 인자로 넘기고 업로더가 각 `PUT` 직전에 부른다(099 "HTTP 호출 하나 직전마다 `renew`"를 훅 안까지 잇는다).
  펜스는 DB의 `lease_owner`·`lease_until_ms`로 판정하므로 콜백은 돌려받은 `Claim`을 버려도 된다. httpx 타임아웃은 연결·읽기·쓰기 단계별이라 큰 본문 하나가 120초를 넘길 이론상 위험이 남는다 —
  그때 다른 소유자가 같은 경로에 **같은 바이트**를 덮어쓰므로 결과가 같고(R4), outbox 쓰기는 펜스가 막는다. L1에서 최대 묶음 크기의 실제 시간을 잰다.
- 2026-12-23 설계: **필수 artifact 없음(105 F1)** — 훅이 새 예외 `ArtifactsUnavailableError(reason: StopReason)`를 던지고 전송자가 `stop(claim, reason, reason.value)`로 멈춘다.
  대안 (a) `TrackingTransportError(PERMANENT)`: `stopped/permanent`와 HTTP 4xx가 섞여 원인이 안 보인다. (b) 그 밖의 예외: 48번 헛재시도 뒤 `attempts_exhausted`. (c) artifact 없이 `finalize`: F1이 금지. 셋 다 버린다.
  멈춤은 099 `stop` 그대로라 스풀·사건·`run_id`를 지우지 않고(105 4절), 099 `requeue`가 다시 `pending`으로 돌린다. `unsupported_version`은 디코더를 배포한 뒤 `requeue`로 풀린다(105 6절 호환 규칙). `corrupt`·`absent`의 운영 정리는 Z6(확정 Q2, 후속 조건 C2).
- 2026-12-23 설계: 스풀 상태 확인을 **`PUT` 전에** 한다(요청 0개). 전송자 순서상 종료 `log-batch`는 이미 보냈으므로 멈춘 Run은 MLflow에서 파라미터·지표가 있는 `RUNNING`이고 `tracksync.finalized` 태그가 없다.
  099 6절 순서(종료 `log-batch` → 훅 → `update_run`)는 바꾸지 않는다 — `log-batch`는 멱등이고, 순서를 바꾸면 099 재전송 표가 다시 열린다. 조회 쪽은 "`tracksync.finalized=true`만 끝난 Run"으로 읽는다.
- 2026-12-23 설계: 수명주기 인자는 `upload_artifacts: ArtifactUpload | None`(쓰는 곳 없음, 101 3절)을 **`artifact_uploads: bool = False`**로 바꾼다. 업로더는 수명주기가 만든 같은 `TrackingOutbox`·`MlflowRestClient`가 있어야 만들 수 있어 바깥에서 넘길 수 없다.
  `api/main.py`는 이 인자를 넘기지 않는다 → G-Z5 닫힘. 켜는 것은 Z2와 한 변경(계약 9절).
- 2026-12-23 설계: 개인정보 — 업로드 바이트는 `build_artifact_bundle`이 104 출력 검사(ASCII·URL·이메일·능동 콘텐츠·CSV 수식)를 통과시킨 묶음 그대로다. 업로더는 로그를 남기지 않고, 오류는 094 고정 문구(작업·종류·상태·오류 코드)뿐이며,
  전송자의 멈춤 로그·`last_error`는 `StopReason` 값뿐이다. URL 경로에는 실험 id·run id·고정 파일 이름만 들어간다(분석 키 없음 — 키는 매니페스트·`summary.json` 안에 이미 Run 태그와 같은 익명 값으로 있다).
- 2026-12-23 총괄 확정(T1 전): Q1 (a)·(b)·(c) 제안대로 승인(다른 트리 안 수명주기 훅 호출자 없음 확인), 업로드 기본 꺼짐·훅 없는 동작 보존·파이프라인 연결 없음. Q2 멈춘 행 보존, 자동 끝내기·삭제 없음, 폐기 방침은 Z6 사용자 결정으로 이관(G-Z5 전 필요), 면제 없음.
  계약·태스크 내용은 바뀌지 않고 시작 조건·참조만 맞췄다. 미결 사항 없음.
- 2026-12-23 설계: D·E 정의는 업로드에서 바꾸지 않는다. 히스토그램·비율·평가 상태(정답 없으면 평가 불가)는 104 렌더러가 만든 바이트 그대로 간다.
- 2026-12-23 T1 검토: 신뢰 프록시 업로드(`4dae6f7`)가 AC-1·AC-2와 계약 2·7절과 같다(규칙 1~4 순서로 `fullmatch`, 실패는 요청 없이 `upload_artifact`·`PERMANENT`·상태·오류 코드 없음, 기준 URI + `api/2.0/mlflow-artifacts/artifacts/<exp>/<rid>/artifacts/<path>`로만 `PUT`, 본문 그대로·`Content-Type: application/octet-stream`·질의 없음, 분류는 멱등 열·2xx 본문 미해석, `request()`는 `_send` 공유 뒤에도 094 77건 무수정 통과). 합성 탐침 8건 통과. 문서 정정 없음. T2를 시작해도 된다.
- 2026-12-23 T2 검토: 훅 리스 갱신·멈춤 이유(`95e47e1`)가 AC-3과 계약 1·3·7절과 같다(`StopReason` 셋 추가뿐, 콜백은 DB 펜스로 갱신하고 잃으면 `LeaseLostError` → `LEASE_LOST`, `ArtifactsUnavailableError` → `stop`·경고 로그·`STOPPED`·종료 사건 `pending`·스풀·`attempts` 보존·`requeue` 복구, 훅 없는 경로 불변, 099 테스트는 시그니처 두 곳과 import만). 합성 탐침 5건 통과. 문서 정정 없음. T3를 시작해도 된다.
- 2026-12-23 T3 검토: 스풀 묶음 업로더(`505a0fa`)가 AC-4~AC-9와 계약 1·4·7절과 같다(요청 전 세 상태 멈춤, 앞 열 개 묶음 순서 + `manifest.json` 마지막, `PUT`마다 직전 `renew()`, 첫 실패에서 끊고 예외 그대로, 스풀 읽기만·로그 없음, 재시도·재시작·`requeue`에 같은 바이트, 신뢰 경로 밖 `artifact_uri`는 `stopped/permanent`, 실패 문구·로그에 식별자 없음, import 여덟 이름뿐, `spool.py`·`recorder.py` 무변경). 합성 탐침 4건 통과. 문서 정정 없음. T4를 시작해도 된다.
- 2026-12-23 T4 검토: 수명주기 연결(`42df923`)이 AC-10과 계약 5절과 같다(`artifact_uploads: bool = False`가 101 `upload_artifacts`를 대체, 켤 때만 같은 `TrackingOutbox`·같은 `MlflowRestClient`로 `SpoolArtifactUploader`를 만들어 전송자에 넘김, 기본값은 101 동작 그대로 `PUT` 0개·`FINALIZED`·스풀 삭제, 다른 단계·정리·로그 불변, `api/main.py` 무변경으로 G-Z5 닫힘, 101 수명주기·lifespan 테스트 무수정 통과). 합성 탐침 7건 통과. 문서 정정 없음. T1~T4 모두 커밋됐고 spec-verify를 시작해도 된다.
- 2026-12-24 **C2 사용자 결정(선택지 1)**: 중단된 전송(멈춘 행 `artifacts_*`·`permanent`·`attempts_exhausted`)은 스풀·사건·`run_id`를 그대로 **보존**하고, 다시 보내는 길은 **관리자 수동 재시도뿐**(114 조회 → 115 requeue, 115 자격 그대로)이다. 폐기 기능·자동 삭제·자동 성공 처리·artifact 없이 끝내기(`finalize`)는 **만들지 않는다**. 그래서 멈춘 행은 MLflow에서 `tracksync.finalized` 없는 `RUNNING`으로 남고, `MlflowRun`을 `FAILED`·`KILLED`로 바꾸는 처리도 없다. 이 결정은 115 자격(D8: `permanent`·`attempts_exhausted`·스풀 없는 행만)을 넓히지 않는다 — `artifacts_*` 행은 보존된 채 멈춰 있고 114로 보인다. C2가 충족돼 G-Z5 조건 중 C2는 닫혔다(C1 통과, C3 = 116 T3, **C4 Dev는 별도 관문으로 그대로**). 위 2026-12-23 기록·검증 기록은 바꾸지 않는다.

## 총괄 확정 결정 (2026-12-23, T1 전)

설계 때 열어 둔 Q1·Q2를 총괄이 아래처럼 확정했다. 구현은 이 표를 따른다.

| # | 질문 | 확정 | 106에서의 의미 |
|---|---|---|---|
| Q1 | 선행 계약 세 곳을 106이 대체해도 되나 — (a) 099 6절 `ArtifactUpload`에 세 번째 인자 `renew` 추가(기존 훅 테스트 두 곳 시그니처 수정), (b) 099 5절 `StopReason`에 `artifacts_absent`·`artifacts_unsupported_version`·`artifacts_corrupt` 추가와 전송자의 `ArtifactsUnavailableError` 처리, (c) 101 3절 `upload_artifacts` → `artifact_uploads: bool` | **(a)·(b)·(c) 모두 제안대로 승인** | 계약 3·5·8절 그대로. 트리 안에서 `open_tracking_runtime(..., upload_artifacts=...)`를 넘기는 곳은 없다(총괄 확인, `api/main.py`는 인자 없이 호출 — 설계 때 `grep`으로도 같음). 업로드는 **기본 꺼짐**(`artifact_uploads=False`), 훅 없을 때의 099·101 동작(artifact 없이 `finalized`)은 그대로, 파이프라인 연결 없음. 선행 문서 주석은 통합 단계(후속 F2) |
| Q2 | `artifacts_absent`·`artifacts_unsupported_version`·`artifacts_corrupt`로 멈춘 행을 어떻게 다루나 | **멈춘 행을 보존한다. 자동 `finalize`·자동 성공·자동 삭제 없음.** 운영 폐기·"artifact 없이 끝내기" 방침은 Z6로 옮기고 **사용자 결정이 G-Z5를 열기 전에 필요**하다. 면제(waiver) 없음 | 106은 099 `stop`으로 멈추고 행·사건·스풀을 남기며 099 `requeue`만 복구 경로로 둔다(계약 3·4절). 폐기·끝내기 코드는 만들지 않는다 |

## 미결 사항

없음. T1~T4는 위 확정 결정과 계약 1~7절만으로 구현할 수 있다. 남은 결정(Z6 폐기 방침)은 106 구현이 아니라 G-Z5를 여는 조건이다(계약 9절, 아래 후속 조건).

## 후속 조건 (106 구현과 분리)

| # | 조건 | 결정·실행 주체 | 막는 것 |
|---|---|---|---|
| C1 | 로컬 MLflow 관문 L1 통과(계약 9절) | 총괄 승인 뒤 실행 | G-Z5 |
| C2 | 멈춘 행(`artifacts_*`·`permanent`)의 운영 폐기·"artifact 없이 끝내기" 방침(Q2에서 Z6로 이관) | **사용자 결정 — 결정됨(2026-12-24, 선택지 1)**: 보존 + 114·115 관리자 수동 재시도만, 폐기·자동 삭제·자동 성공·artifact 없이 끝내기 없음(결정 기록) | ~~G-Z5~~ 충족 |
| C3 | Z2 `analysis_finished(..., artifacts=...)`와 `api/main.py` `artifact_uploads=True`를 한 변경으로 켬 | 총괄 배정 | G-Z5 |
| C4 | Dev 배포·1 GiB 정상 상태(G-Z6) | 총괄 | Dev 활성화 |

## 검증 기록

- 날짜: 2026-12-23. 검증자: Claude(Orca 작업자, spec-verify, 총괄 독점 계산 승인 하에 실행). 커밋 범위 `3658142..77ff026`(설계 `96cf09c` ~ T4 검토 `77ff026`, 구현 `4dae6f7`·`95e47e1`·`505a0fa`·`42df923`).
- 전제: tasks.md T1~T4 체크 모두 완료, 작업 트리 깨끗. `3658142..HEAD`에서 `specs/106-*` 밖 변경은 태스크 표의 9개 파일뿐(`rest.py`·`outbox.py`·`sender.py`·`uploader.py`·`lifecycle.py`, `tests/test_tracking_sender.py`·`test_tracking_upload.py`·`test_tracking_upload_outbox.py`·`tracking_upload_fixtures.py`).
  `api/`·`spool.py`·`recorder.py`·`docs/`·`specs/README.md`는 이 범위에서 무변경.
- 백엔드 관문(`PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·동기화·네트워크 없음): `ruff check .` All checks passed, `ruff format --check .` 745 files already formatted, `mypy` Success: no issues found in 104 source files,
  `pytest -q` **1895 passed, 8 deselected**(69.58s), 커버리지 TOTAL 6286문·0 누락·1402분기·0 부분 **100.00%**(Required test coverage of 100% reached). `rest.py` 194문·44분기, `sender.py` 146·34, `uploader.py` 22·8, `lifecycle.py` 147·40, `outbox.py` 374·86 모두 100%.
  106·관련 파일 묶음(`test_tracking_upload.py`·`test_tracking_upload_outbox.py`·`test_tracking_sender.py`·`test_tracking_lifecycle.py`·`test_tracking_lifespan.py`) `--no-cov -rA` 163 passed.
- 프론트엔드: 106은 프론트 변경이 없어 돌리지 않았다. E2E(`8 deselected`, e2e 마커)·브라우저·화면 확인: 해당 없음 — 앱 경로에서 꺼진 tracking 모듈이고(`artifact_uploads` 기본 `False`, Z2 미연결) 작업 지시가 Docker·L1·활성화·포트·E2E·실제 서비스를 금지했다.

| AC | 테스트(`-rA`로 실행·통과 확인, [n]은 매개변수 수) | 결과 |
|---|---|---|
| AC-1 | `test_tracking_upload.py::test_upload_puts_bytes_to_the_trusted_proxy_path`[11], `::test_untrusted_upload_destinations_are_refused_without_a_request`[25] | 통과 |
| AC-2 | `test_tracking_upload.py::test_upload_results_are_classified_as_idempotent`[21] | 통과 |
| AC-3 | `test_tracking_upload_outbox.py::test_hook_renewal_keeps_the_lease_across_a_slow_upload`[2], `::test_unavailable_artifacts_stop_the_row_with_their_reason`[3], `::test_lost_lease_inside_the_hook_ends_the_pass`, `test_tracking_sender.py`(훅 시그니처 두 곳 외 무수정) | 통과 |
| AC-4 | `::test_uploader_puts_the_bundle_with_the_manifest_last`[3], `::test_uploader_refuses_unavailable_spools_without_a_request`[3], `::test_uploader_stops_at_the_first_failed_put`[3] | 통과 |
| AC-5 | `::test_sender_finalizes_after_uploading_the_bundle`[3] | 통과 |
| AC-6 | `::test_failed_uploads_replay_identical_bytes`[3](503 재시도·엔진 재시작·403 `requeue`) | 통과 |
| AC-7 | `::test_unavailable_or_untrusted_artifacts_stop_with_evidence_kept`[6] | 통과 |
| AC-8 | `::test_upload_lease_is_renewed_per_put_and_fenced`[2] | 통과 |
| AC-9 | `::test_upload_failures_leak_no_identifiers`[9], `::test_uploader_module_imports_only_allowed_modules` | 통과 |
| AC-10 | `::test_runtime_wires_the_uploader_only_when_asked`[2], `::test_app_lifespan_keeps_artifact_uploads_off`, 101 `test_tracking_lifecycle.py`·`test_tracking_lifespan.py` 무수정 | 통과 |

- 계약 대조(코드 직접 읽음): 2절 — `artifact_proxy_path`가 run id `[0-9a-f]{32}` → `artifact_uri` `mlflow-artifacts:/<숫자>/<32hex>/artifacts` `fullmatch`·run id 일치 → 경로 정규식(`..`·`%`·`?`·`#`·`\`·대문자 거절) 순서로 보고, 실패는 요청 없이 `TrackingTransportError(UPLOAD_ARTIFACT, PERMANENT)`. 요청은 설정 기준 URI + `api/2.0/mlflow-artifacts/artifacts/<exp>/<rid>/artifacts/<path>`로만 가는 `PUT`, 본문 그대로·`Content-Type: application/octet-stream`·질의 없음, URI 안의 스킴·호스트를 쓰지 않음(**프록시 안전**).
  분류는 `request()`와 공유한 `_send`의 멱등 열이고 2xx 본문을 읽지 않음, 예외 `from None`. 3절 — `StopReason` 세 값 추가뿐, `LeaseRenewal`·세 인자 `ArtifactUpload`, 콜백은 `outbox.renew`(DB 펜스, 잃으면 `LeaseLostError` → `LEASE_LOST`), `ArtifactsUnavailableError` → `stop(claim, reason, reason.value)`·값만 경고 로그·`STOPPED`, `update_run`·`set_tag`·`finalize` 없음.
  **훅 없는 호환**: `upload_artifacts=None` 경로는 그대로라 099 동작(artifact 없이 `finalized`, 스풀 삭제)이 유지됨. 4절 — `SpoolArtifactUploader`는 스풀 읽기 → 세 상태면 요청 전 이유별 예외 → `manifest.json` 마지막 안정 정렬 → 파일마다 `renew()` 다음 `upload_artifact`, 예외 미포착·로그 없음·스풀 쓰기/삭제 없음, import 여덟 이름.
  5절 — `artifact_uploads: bool = False`, 켤 때만 같은 `TrackingOutbox`·`MlflowRestClient`로 업로더 생성. 1절 변경 파일 범위 일치. 설계 원칙: 이 스펙 diff 추가 줄에 `Any`·`# type: ignore`·`sleep`·맨 컬렉션·문자열 상태 리터럴·`setlister.api` import 없음, 새 Protocol 없음. 일치.
- 합성 근거: 104 합성 사실 세 개·105 스풀, `tmp_path` 임시 outbox 파일, `httpx.MockTransport` 가짜 MLflow만 썼다. 재전송(503 → 다음 시각 같은 바이트, 엔진 dispose 뒤 새 엔진·새 전송자, 403 `stopped/permanent` → `requeue` → `FINALIZED`), 리스 갱신(`PUT`마다 60초 → `FINALIZED`)과 펜싱(121초 + 다른 소유자 → `LEASE_LOST`·이후 요청 없음 → 다른 소유자가 같은 바이트로 마침),
  실패 보존(세 스풀 상태·신뢰 경로 밖 `artifact_uri` 세 경우 모두 runs 멈춤 열 외·events·스풀 `table_dump` 불변, `requeue` 뒤 같은 이유로 재멈춤, 변조 복구 뒤 `FINALIZED`)이 모두 위 테스트로 통과했다.
- **수명주기 opt-in 꺼짐·G-Z5 유지 확인**: `src/`에서 `artifact_uploads`를 쓰는 곳은 `lifecycle.py` 정의뿐이고 `api/main.py`는 `open_tracking_runtime(os.environ, data_root=pipeline.DATA_ROOT)` 그대로(인자 없음 → 업로더 없음), `analysis_finished(..., artifacts=...)`를 넘기는 곳 없음(Z2 미연결). **106으로 G-Z5는 열리지 않는다.**
- 한계: 실제 MLflow·L1·Docker·Dev·실제 데이터·E2E·브라우저는 확인하지 않았다(범위 밖·금지). 커버리지는 합성 사실 기준이다. httpx 단계별 타임아웃이라 큰 본문 하나가 리스 120초를 넘길 이론상 위험은 남는다(같은 바이트 덮어쓰기라 결과 같음, L1에서 실측 — 결정 기록). 서버가 GET에 붙이는 형식·1 GiB 동작은 미입증(Y1 한계).
  `specs/README.md` 현황 갱신은 총괄 몫이라 이 커밋에 넣지 않았다(F5).
- G-Z5를 열기 전 남은 조건(위 후속 조건 그대로): C1 로컬 MLflow 관문 L1 통과(총괄 승인 뒤), C2 멈춘 행 폐기·"artifact 없이 끝내기" 방침 **사용자 결정**(Z6), C3 Z2 `artifacts=`와 `api/main.py` `artifact_uploads=True`를 한 변경으로 켬, C4 Dev 1 GiB 정상 상태(G-Z6, Dev 활성화 조건). 후속 과제 F1~F5 그대로.

## 후속 과제 (106 완료 조건 아님)

| # | 과제 | 담당 / 시점 |
|---|---|---|
| F1 | 로컬 MLflow 관문 L1(계약 9절) 실행·보고 | 총괄 승인 뒤, 106 Done 다음 |
| F2 | 099 contract 5·6절, 101 contract 3·7절에 "106이 대체" 주석 반영 | 총괄, 통합 단계(105 F2와 함께) |
| F3 | 멈춘 행 조회·정리 CLI(이유·스풀 크기 표시, 후속 조건 C2의 사용자 결정 뒤) | Z6-Ops, 사용자·총괄. 2026-12-24 C2 결정으로 **조회(114)·수동 재시도(115)만** — 정리(폐기·끝내기) CLI는 만들지 않는다 |
| F4 | Dev 메모리 1 GiB 정상 상태·업로드 시간 확인(Y1 한계) | G-Z6, 총괄 |
| F5 | `specs/README.md` 현황 표에 106 행 추가 | 총괄(공용 문서) |

## 후속 연동 (이 스펙 밖)

| ID | 106이 남기는 것 | 순서·관문 |
|---|---|---|
| L1-Local | `SpoolArtifactUploader`, `MlflowRestClient.upload_artifact` | 계약 9절 절차. 통과해야 G-Z5 후보 |
| Z2-Pipeline | `open_tracking_runtime(..., artifact_uploads=True)` + `analysis_finished(..., artifacts=...)` | **두 가지를 한 변경으로** 켠다(하나만 켜면 스풀 없는 멈춤 또는 artifact 없는 `finalized`). 후속 조건 C1·C2 뒤 |
| Z6-Ops | `StopReason.ARTIFACTS_*`, `requeue`, `artifact_spool(key)` | 멈춘 행 조회에 이유·스풀 크기 표시, 폐기 방침(후속 조건 C2 — 사용자 결정, 2026-12-24 결정: 폐기 없음·보존·114/115 수동 재시도만) |
| G-Z5 | — | 계약 9절 조건이 모두 참일 때 총괄이 연다. 106으로는 열리지 않는다 |
