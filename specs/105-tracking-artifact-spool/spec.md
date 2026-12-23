---
id: "105"
title: MLflow artifact 사실 스풀 v1 (종료 기록과 같은 트랜잭션, 재시작·재시도 재생성, finalized 뒤 삭제)
status: Done           # 2026-12-23 설계·Q1~Q5 확정, T1~T6 구현, 같은 날 spec-verify 통과(검증 기록)
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099", "101", "102", "104"]
---

# 105 MLflow artifact 사실 스풀 v1 (Z5-Spool)

> 작성 기준: A 워크트리 `feature/mlflow-service-tracking`, HEAD `f53329c`(104 T1~T7 구현·spec-verify `Done`).
> 104 spec.md 미결 **D1 추천안**을 그대로 확정한다: `ArtifactFacts` 정규 JSON을 **outbox SQLite의 새 테이블**에 `add_terminal`과 **같은 트랜잭션**으로 넣고, `finalized`가 되는 트랜잭션에서 지운다.
> 정의 출처: 핸드오프 A절(비동기 전송·영속 재시도·재시작 복구·중복 방지, MLflow 장애가 분석·오디오 삭제를 막지 않음, 원본·URL·이메일·인증 정보·메모 제외),
> 099 contract 2절(엔진·스키마·`user_version`)·3절(`add_terminal`·`DUPLICATE`/`CONFLICT`)·4절(리스·펜싱)·5절(실패·멈춤·`requeue`)·6절(`ArtifactUpload` 훅 순서)·7절(기록기 예외 없음)·8절 Z3·Z5·9절(커밋 뒤 기록),
> 101 contract 7절 **G-Z5**, 102 contract 8절(`build_run_payload`·`RunPayload`), 104 contract 2·3·9·11절(`ArtifactFacts`·`ARTIFACT_SCHEMA_VERSION`·`build_artifact_bundle`·`check_artifact_privacy`·JSON 왕복 같은 바이트),
> 094 Y1 로컬 확인 보고(`../qa/.agent-reports/orca-handoff/Y1-local.md` — PUT 경로·같은 파일 재전송·덮어쓰기 확인, Dev 1 GiB 미입증, **업로더 통합 전까지 G-Z5 유지**).
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·다른 스펙 문서는 바꾸지 않았다.

## 배경

104로 "종료 시점 사실(`ArtifactFacts`) → 결정적 artifact 묶음"은 순수 함수로 확정됐다(JSON 왕복 → 같은 바이트, 104 AC-7).
그러나 그 사실을 **재시도 동안 보관하는 곳이 없다**.

- 099 `add_terminal`(`src/setlister/tracking/outbox.py`)은 `TerminalEvent`(Run 본문)만 저장한다. 전송자의 artifact 훅 `ArtifactUpload(analysis_key, MlflowRun)`(099 6절)은
  키와 Run만 받으므로, 훅이 묶음을 다시 만들 입력이 없다.
- 오디오는 종료 직후 지워지고(099 9절 1: `commit` → `remove_source_dir` → `analysis_finished`), 사용자는 그 뒤 트랙을 고칠 수 있다.
  현재 앱 DB로 다시 만들면 첫 종료 Run 값(099 `CONFLICT` 규칙)과 어긋난다(104 결정 기록). 훅은 익명 키만 알아 source를 거꾸로 찾을 수도 없다.
- 그래서 **종료 기록과 같은 순간의 사실 스냅샷**이 종료 사건과 함께 살아남아야 한다. 따로 저장하면(파일·다른 DB) 둘 중 하나만 남는 틈이 생긴다.
  같은 SQLite 파일·같은 `BEGIN IMMEDIATE` 트랜잭션이면 "종료 사건이 있으면 그때의 스풀도 있다(또는 처음부터 없었다)"가 성립한다.
- `finalized`가 된 행은 099가 다시 보내지 않으므로, 그 뒤의 스풀은 쓸모없는 사본이다. 같은 트랜잭션에서 지운다.

105는 **보관만** 한다. 업로드(Z5-Upload)·파이프라인 연결(Z2)·Dev는 하지 않으며 **G-Z5는 닫힌 채로 남는다.**

## 범위와 완료 조건

T1~T6으로 끝난다. 바꾸는 제품 파일은 `src/setlister/tracking/outbox.py`(스키마 2·스풀 테이블·`add_terminal` 선택 인자·`finalize` 정리·읽기),
새 모듈 `src/setlister/tracking/spool.py`(사실 ↔ 스풀 문서, 재생성 읽기), `src/setlister/tracking/recorder.py`(`analysis_finished`의 선택 인자 `artifacts`) 세 개다.
테스트는 새 파일 `tests/test_tracking_spool.py`(unit)·`tests/test_tracking_spool_outbox.py`(integration)·도우미 `tests/tracking_spool_fixtures.py`, 그리고 099 테스트 `tests/test_tracking_outbox.py`의 **기존 단언 세 개**(스키마 버전, 테이블 집합, 비공개 입력 거절 뒤 `counts() == before == [0, 0, 0]`)만 고친다(T1, 계약 1절 표).
합성 사실(104 `tests/tracking_artifact_fixtures.py`, import만)과 `tmp_path`의 임시 outbox 파일만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.

바꾸지 않는 것: `sender.py`(훅 시그니처·순서 그대로), `lifecycle.py`(`upload_artifacts=None` 그대로), `payload.py`, `artifacts.py`, `rest.py`·`batch.py`·`keys.py`·`config.py`,
`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`, 102·104 도우미, `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·배포 설정·`docs/`·`specs/README.md`, 다른 스펙 문서.

**105가 끝나도 101 G-Z5는 열리지 않는다.** 앱 어디에서도 `artifacts=`를 넘기지 않는다(Z2 미연결). 전송자는 여전히 artifact 없이 `finalized`가 되고, 그때 스풀은 지워진다 —
그래서 **Z5-Upload가 훅을 넘기기 전에는 Z2가 `artifacts=`를 넘겨서는 안 된다**(G-Z5 조건에 더한다, 계약 9절).

## 사용자 스토리

- 운영자로서 MLflow가 며칠 내려가 있다가 살아나도, 그 사이 앱이 재시작되고 오디오가 지워지고 사용자가 트랙을 고쳤어도, artifact가 **종료 시점 사실**로 다시 만들어지길 원한다.
- 운영자로서 종료 기록은 남았는데 artifact 입력만 사라지는(또는 그 반대) 반쪽 상태를 보고 싶지 않다.
- 운영자로서 이미 끝난 Run의 사본이 outbox 파일에 쌓여 디스크를 채우지 않길 원한다.
- 사용자로서 재시도용으로 남는 사본에도 내 영상 제목·URL·이메일·메모·곡명이 없길 원한다.
- 개발자로서 v1 outbox 파일을 가진 채 새 버전으로 올려도 기존 행이 그대로 이어지길 원한다.

## 요구사항

- R1 (FR-15). outbox 스키마 버전 2는 기존 두 테이블을 바꾸지 않고 스풀 테이블 하나를 더한다. 버전 0(새 파일)·1(099 파일)은 한 트랜잭션에서 2로 올라가며 기존 행·사건은 바이트 그대로이고 스풀은 없다. 그 밖의 버전은 지금처럼 거절한다.
- R2 (FR-15). 스풀은 **첫 종료 사건과 같은 트랜잭션**에서만 들어간다. 둘 중 하나의 쓰기가 실패하면 등록·종료 사건·스풀이 모두 남지 않는다.
- R3 (FR-15). 같은 분석의 두 번째 `add_terminal`(같은 값 `DUPLICATE`, 다른 값 `CONFLICT`, 스풀 없던 종료 뒤 스풀을 들고 온 호출 포함)은 원래 종료 사건·원래 스풀(또는 스풀 없음)을 바꾸지 않는다.
- R4 (FR-15). 스풀은 `finalize`와 **같은 트랜잭션**에서 지워지고, 그 밖의 상태 변화(진행·실패·백오프·멈춤·`requeue`·`release`·`renew`·리스 상실)에서는 남는다. `finalized` 행에 스풀이 있는 상태는 생기지 않는다.
- R5 (FR-15, NFR-10). 스풀 문서는 `ArtifactFacts`의 정규 JSON(ASCII, 키 정렬, 공백 없음)과 artifact 스키마 버전이고, 저장 시 SHA-256을 함께 남긴다. 엔진을 닫았다 다시 열어도(재시작) 스풀에서 만든 묶음이 원래 사실의 `build_artifact_bundle`과 같다(오디오·앱 DB 불필요).
- R6 (FR-15). 스풀로 넣는 사실은 같은 분석의 종료 기록과 맞아야 한다(분석 키·`run_kind`·시작 태그·outcome·`end_time_ms`·`RunRecord`가 `build_run_payload(facts.analysis)`와 같음). 어긋나면 스풀만 건너뛰고 종료 기록은 099대로 남는다.
- R7 (NFR-04). 스풀 문서는 104 출력 검사(`check_artifact_privacy`)를 통과해야 들어가고, outbox는 인쇄 가능한 ASCII·크기 한도(8 MiB) 밖을 거절한다. 오류·로그 문구에 키·본문·값 원문이 없다.
- R8 (FR-15). 읽기는 상태 넷 — `ready`(묶음), `absent`(스풀 없음), `unsupported_version`(모르는 artifact 버전, 지우지 않음), `corrupt`(체크섬·JSON·구조·키 불일치) — 중 하나를 돌려주고 내용 문제로 예외를 던지지 않는다. 104 상한을 꽉 채운 사실도 한도 안에 들어간다.
- R9 (FR-15). 기록기는 `artifacts`를 받아도 099 7절 계약(예외 없음·네트워크 없음·`ADDED`/`DUPLICATE`면 `True`)을 지키고, 스풀 생성 실패는 경고 한 줄(클래스 이름)로 낮춘다. `artifacts`가 없으면 099와 같다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 새 outbox 파일 / When `ensure_outbox_schema`를 두 번 부르면 / Then `user_version`이 2, 테이블이 정확히 `tracking_outbox_runs`·`tracking_outbox_events`·`tracking_outbox_artifacts`이고 스풀 테이블 열·PK·FK가 계약 2절대로다. `user_version=7` 파일은 099 문구로 거절되고 파일이 바뀌지 않는다 | R1 | integration |
| AC-2 | Given 099 v1 스키마 파일(`user_version=1`, 두 테이블)에 `pending`(진행·종료 사건)·`stopped`·`finalized` 행이 있다 / When `ensure_outbox_schema`를 부르면 / Then `user_version` 2, 두 테이블의 모든 행이 이전 덤프와 같고 스풀 테이블은 비어 있으며 세 키 모두 `artifact_spool(key) is None`이다. 다시 불러도 같다 | R1 | integration |
| AC-3 | Given 등록된(또는 등록 전) 분석 / When `add_terminal(..., artifact_spool=문서)`이 `ADDED`면 / Then 종료 사건 하나와 스풀 행 하나(버전·본문·`sha256`·`size_bytes`·`created_ms=now_ms`)가 있다. 인자가 없으면 스풀 행이 없다. 문서가 형식 밖(버전 `"0"`·`"v1"`, 빈 본문·비 ASCII·줄바꿈, 한도 + 1바이트)이면 계약 문구의 `OutboxPayloadError`이고 아무것도 쓰지 않는다. 스풀 삽입을 실패시키면(테스트 트리거) `SQLAlchemyError`가 나고 runs·events·스풀 어디에도 그 키가 없다 | R2, R7 | integration |
| AC-4 | Given 스풀과 함께 종료된 분석과 스풀 없이 종료된 분석 / When 같은 종료로 다른 문서·문서 없음을, 다른 종료로 새 문서를, 스풀 없던 분석에 문서를 넣으면 / Then 결과가 각각 `DUPLICATE`·`DUPLICATE`·`CONFLICT`·`DUPLICATE`이고 원래 사건 본문과 원래 스풀(본문·`sha256`·`created_ms`) 또는 "스풀 없음"이 그대로다 | R3 | integration |
| AC-5 | Given 스풀이 있는 행 / When `record_failure`(일시)·`release`·`renew`·`stop`·`requeue`를 거치면 스풀이 남고, 리스를 잃은 `finalize`는 `LeaseLostError`로 스풀·사건을 바꾸지 않으며, 스풀 삭제를 실패시킨 `finalize`는 예외로 행 `pending`·사건 `pending`·스풀을 그대로 두고, 정상 `finalize`는 행 `finalized`와 함께 스풀을 지운다 / Then 어느 시점에도 `finalized` 행에 스풀이 없다 | R4 | integration |
| AC-6 | Given 세 합성 사실과 그 사실로 만든 시작·종료 / When `encode_artifact_facts`를 부르면 / Then 문서 버전이 `"1"`, 본문이 계약 4절 정규 JSON(ASCII·키 정렬·`,`/`:` 구분)이고 두 번 같으며 `check_artifact_privacy`가 그 본문 한 파일로 불린다. 키·`run_kind`·시작 태그·outcome·`end_time_ms`·`RunRecord` 중 하나가 다르면 `ArtifactSpoolError("artifact facts do not match the terminal record")`, 한도를 넘으면 `"artifact facts exceed the spool size limit"`이다. 104 상한(구간 20,000·트랙 5,000·음량 86,400)을 가장 긴 값으로 채운 사실도 8 MiB 안이다 | R5, R6, R7, R8 | unit |
| AC-7 | Given 세 합성 사실을 스풀과 함께 넣은 outbox / When 엔진을 닫고 새 엔진으로 다시 열어(재시작) 일시 실패를 두 번 기록한 뒤 `load_artifact_bundle`을 부르면 / Then `ready`이고 묶음이 원래 사실의 `build_artifact_bundle`과 `==`다. 스풀 없음·`finalize` 뒤는 `absent`, 버전 `"2"`는 `unsupported_version`이고 스풀이 남는다. 본문·`sha256` 변조, JSON이 아닌 본문, 다른 키의 사실은 `corrupt`이고 예외가 없다 | R5, R8 | integration |
| AC-8 | Given 기록기 / When `analysis_finished(..., artifacts=사실)`을 부르면 / Then `True`이고 스풀이 기록기가 만든 키(사실의 키가 아니라 salt 키)로 들어간다. 사실이 종료 기록과 어긋나면 `True`이고 종료 사건만 있으며 경고 `tracking recorder analysis_finished artifacts skipped: ArtifactSpoolError` 한 줄(키·값 없음)이다. 같은 호출을 다시 하면 `True`이고 원래 스풀이 그대로다. `artifacts`가 없으면 099와 같은 결과다. `recorder.py`는 여전히 `httpx`·`rest`·`sender`를 import하지 않고, `spool.py`는 계약 1절 허용 import만 쓴다 | R6, R9 | integration |

## 계약

[contract.md](contract.md).

## 데이터 변경

앱 DB(`docs/erd.md`) 변경 없음. **outbox 파일**(앱 DB와 별개, 099 2절)에 테이블 `tracking_outbox_artifacts`를 더하고 `user_version`을 2로 올린다(계약 2절).

## 범위 밖

- **업로드(Z5-Upload)**: `ArtifactUpload` 구현, PUT·헤더·응답 분류, `absent`/`unsupported_version`/`corrupt`를 Run에 어떻게 남길지(후속 F1), 전송자·수명주기 연결.
- **파이프라인 연결(Z2)**: ORM → `ArtifactFacts`, `analysis_finished(artifacts=...)` 호출, 시작 시 재조정. G-Z5 전 Dev 비활성.
- **Dev**: 배포·Compose·실제 MLflow·실제 데이터·소급 등록. outbox를 앱 DB로 옮기기(Z3).
- 멈춘 행의 배포 스풀 보존 기한·운영 정리 CLI(Z6, 후속 F3), 24시간 초과 분석(Z5-Limits).

## 결정 기록

- 2026-12-23 설계: 104 D1 추천안을 확정한다 — 저장 단위는 **사실 정규 JSON**(바이트 묶음보다 작고, 104 AC-7이 같은 바이트 재생성을 보장), 위치는 **outbox SQLite 새 테이블**, 원자성은 `add_terminal`과 **같은 `BEGIN IMMEDIATE` 트랜잭션**, 정리는 **`finalize`와 같은 트랜잭션**의 삭제.
  대안(오디오 디렉터리 밖 파일: 원자성 없음·고아 파일, 묶음 바이트 저장: 크기 큼·버전 고정, 별도 SQLite 파일 `ATTACH`: WAL에서 파일 간 원자성 없음)은 버린다.
- 2026-12-23 설계: `outbox.py`는 `artifacts.py`를 import할 수 없다(`artifacts.py`가 `outbox.RunKind`를 import — 순환). 그래서 outbox는 스풀을 **불투명한 ASCII 문서**(버전 + 본문)로만 다루고 형식·크기만 검사한다.
  사실 ↔ 문서 변환·종료 기록 대조·출력 검사·재생성은 새 모듈 `spool.py`가 맡는다. 구현이 하나뿐인 Protocol은 만들지 않는다.
- 2026-12-23 설계: 스풀은 **첫 종료 사건과 함께만** 들어간다. 종료가 이미 있으면(`DUPLICATE`·`CONFLICT`) 스풀은 건드리지 않는다 — (1) 첫 종료 Run 값과 같은 순간의 사실만 artifact가 된다(099 `CONFLICT` 원칙),
  (2) `finalized` 뒤 재조정 호출이 스풀을 다시 넣어 영영 지워지지 않는 사본을 만들 수 없다, (3) v1 파일의 기존 종료 행에 나중 사실을 붙이지 않는다(추정해 채우지 않음). 대가: v1에서 넘어온 종료 행은 영구히 스풀이 없다(결정 Q2).
- 2026-12-23 설계: 기록기가 **키를 묶는다**. Z2는 salt를 모르므로 `ArtifactFacts.analysis_key`를 정할 수 없다. 기록기는 자신이 만든 salt 키로 `model_copy(update={"analysis_key": key})` 한 뒤(키는 094 `analysis_key` 출력이라 형식이 맞다) 인코딩한다.
  `spool.py`는 문서의 키 = 시작의 키를 다시 확인한다.
- 2026-12-23 설계: 스풀 대조 기준은 102 `build_run_payload(facts.analysis)`다. 시작 태그·outcome·`end_time_ms`·`RunRecord`가 기록기가 넣는 종료와 다르면 artifact `summary.json`이 Run 값과 어긋나므로(104 R3) 스풀을 넣지 않는다.
  종료 기록 자체는 막지 않는다(Run 본문이 artifact보다 중요, 102·104의 "한 부분 버그로 전체를 잃지 않는다" 원칙).
- 2026-12-23 설계: outbox 스키마를 **2로 올린다**(결정 Q1). 099 `ensure_outbox_schema`의 "모르는 버전 거절" 규칙을 그대로 따르면 스풀을 아는 코드와 모르는 코드가 구분된다.
  되돌림(v1 코드로 내림) 시 v1 코드는 v2 파일을 거절 → `open_recorder`가 `None`(추적 꺼짐, 분석·오디오 삭제 영향 없음) → 다시 올리면 행이 그대로 이어진다. 그 사이 종료 기록은 099 9절 4 재조정이 메운다.
  마이그레이션은 `CREATE TABLE`과 `PRAGMA user_version`이 한 트랜잭션이라(SQLite는 둘 다 트랜잭션 안에서 되돌린다) 반쯤 올라간 파일이 없다.
- 2026-12-23 설계: 크기 한도 `ARTIFACT_SPOOL_MAX_BYTES = 8 MiB`. 104 상한을 가장 긴 값(구간 행 ≈ 220 B × 20,000, 트랙 ≈ 150 B × 5,000, 음량 4 B × 86,400, 102 사실 수 KB)으로 채우면 4,924,227바이트(설계 탐침, 합성 사실·메모리만)라 여유가 있다. AC-6이 실제로 채워 확인한다. 같은 탐침에서 세 합성 사실의 압축 본문(4,857·2,211·3,434바이트)이 104 출력 검사를 통과하고, JSON 왕복 사실·묶음·본문이 모두 같았다.
- 2026-12-23 설계: 스풀 본문은 **압축 정규 JSON**(`separators=(",", ":")`, `sort_keys=True`, `ensure_ascii=True`, `allow_nan=False`)이다. 104 `canonical_json`(들여쓰기·끝 줄바꿈, 사람이 읽는 artifact용)과 일부러 다르다 — 크기를 줄이고 한 줄이라 outbox의 "인쇄 가능한 ASCII" 검사(줄바꿈 금지)를 그대로 쓴다.
  행 순서는 보존한다(정렬은 104 빌더가 한다). 그래서 본문 같음은 중복 판정 기준이 아니다 — 중복은 언제나 종료 사건 본문으로 판정한다(099 3절 그대로).
- 2026-12-23 설계: 읽기는 **내용 문제로 예외를 던지지 않는다**(`absent`·`unsupported_version`·`corrupt`). 그렇지 않으면 Z5-Upload 훅이 예외 → 099 "그 밖의 예외 = 일시 실패"로 48번 재시도 뒤 멈춰 Run 본문까지 끝나지 않는다.
  저장소 오류(`SQLAlchemyError`)와 104 빌더 예외(유효한 사실에서는 나지 않는 버그)는 그대로 올린다 — 전자는 099 `STORE_ERROR`, 후자는 일시 실패 규칙을 탄다.
- 2026-12-23 설계: 버전 호환 — 문서에 artifact 스키마 버전을 저장하고 읽을 때 `ARTIFACT_SCHEMA_VERSION`(`"1"`)과 다르면 `unsupported_version`으로 **지우지 않고 남긴다**. 104가 스키마 2를 만들 때는 v1 디코더를 함께 두거나 v1 스풀이 비워진 뒤 배포한다(계약 9절 규칙).
- 2026-12-23 설계: 개인정보 — `ArtifactFacts`에는 원문 필드가 없고(104 R1), 인코딩이 104 출력 검사 1~4번(ASCII·URL·이메일·능동 콘텐츠)을 본문에 다시 적용하며, outbox가 ASCII·크기를 한 번 더 막는다. 스풀은 `finalize`에서 지워진다.
  SQLite `secure_delete`는 켜지 않는다(내용이 익명 사실뿐, 099 엔진 PRAGMA 불변). WAL·빈 페이지에 지워진 본문이 잠시 남을 수 있음을 남는 위험으로 적는다.
- 2026-12-23 설계: 101 **G-Z5는 그대로 닫혀 있다**. 105는 업로더를 넘기지 않으며, 업로더 없이 `artifacts=`를 넘기면 `finalize`가 스풀을 올리지 않은 채 지우므로 Z2는 Z5-Upload 전까지 `artifacts=`를 넘기지 않는다.
- 2026-12-23 총괄 확정(T1 전): Q1 스키마 v2, Q2 소급 사실 없음, Q3 Z5-Upload로 미룸(G-Z5 면제·필수 artifact 없는 자동 성공 승인 없음), Q4 105 대체 표만 쓰고 선행 스펙 주석은 통합 단계, Q5 오프라인 단계에서 `stopped` 스풀은 `finalized`까지 보존(배포 보존·정리는 Z6). 계약·태스크 내용은 바뀌지 않고 참조만 맞췄다. 미결 사항 없음.

- 2026-12-23 설계 정정(T1 STOPPED 뒤): 099 `test_private_or_reserved_payload_is_rejected_before_writing`의 `counts()`는 `OUTBOX_METADATA.sorted_tables` 전체를 센다. 스키마 2에서 테이블이 셋이 되어 기존 `assert counts() == before == [0, 0]`가 23개 매개변수 경우 모두에서 실패했다(`.agent-reports/105-T1.md`).
  T1 허용 범위를 단언 두 줄에서 **기존 단언 세 개**로 넓힌다 — 스키마 버전, 테이블 집합, `[0, 0, 0]`. 세 번째는 세 테이블 모두에 쓰지 않았음을 보는 개인정보 검사를 그대로 유지한다. 범위는 물리 행이 아니라 단언으로 정하고, Ruff 줄바꿈은 허용한다.
  다른 099 테스트(`user_version=7` 거절, `tracking_outbox_runs`만 읽는 검사, `test_tracking_recorder.py`)는 테이블 수에 기대지 않아 그대로다. 그 밖의 계약·테스트·AGENTS.md는 바뀌지 않는다.
- 2026-12-23 T1 검토: 스키마 2와 스풀 테이블(`9ba1ab7`)이 AC-1·AC-2(스풀 읽기 단언은 T2)와 계약 2·8절, 넓힌 T1 범위와 같다(`OUTBOX_SCHEMA_VERSION = 2`, `_ARTIFACTS` 열 6개·타입·not null·PK·FK, 허용 버전 `0·1·2`, 099 기존 테스트는 단언 세 개만 바뀜). 문서 정정 없음. T2를 시작해도 된다.
- 2026-12-23 T2 검토: 첫 종료와 같은 트랜잭션의 스풀 넣기(`a8db852`)가 AC-3·AC-4와 계약 3·8절(`fail_on`)과 같다(검증 순서·문구, 등록까지 되돌리는 원자성, 중복·충돌이 원래 스풀·스풀 없음을 지킴, v1 이전 행 스풀 없음, 099 기존 테스트 무수정 통과). 합성 트리거 탐침 20건 통과. 문서 정정 없음. T3를 시작해도 된다.
- 2026-12-23 T3 검토: `finalize` 끝 스풀 삭제 한 줄(`6c13099`)이 AC-5와 계약 4절과 같다(같은 트랜잭션에서 `_send_event` → `_update_owned(FINALIZED)` → `_ARTIFACTS` 삭제, 다른 메서드는 스풀을 건드리지 않음, `finalized` 행 ∩ 스풀 = ∅). 합성 탐침 7건 통과. 문서 정정 없음. T4를 시작해도 된다.
- 2026-12-23 T4 검토: 스풀 문서 인코딩(`ccde0e0`)이 AC-6과 계약 1·5·8절(`max_size_artifacts`)과 같다(대조 6항목 → 압축 정규 JSON → 한도 → 개인정보 검사 순서·문구, 예외 미포착, `setlister.*` import는 허용 이름만, 최대 사실 4,924,227바이트 통과). 합성 탐침 28건 통과. 문서 정정 없음. T5를 시작해도 된다.
- 2026-12-23 T5 검토: 스풀 디코딩·묶음 재생성(`9ff3d3c`)이 AC-7과 계약 6절과 같다(버전 → 체크섬 → 본문 → 키 순서·문구, `absent`·`unsupported_version`(스풀 보존)·`corrupt`·`ready`, 내용 문제로 예외 없음, 엔진을 닫고 다시 연 뒤와 `TRANSIENT` 재시도 2번 뒤 같은 묶음). 별도 프로세스 재시작 포함 합성 탐침 22건 통과. 비 ASCII 본문을 체크섬 불일치로 낮춘 방어는 계약 의도와 같아 문서 정정 없음. T6를 시작해도 된다.
- 2026-12-23 T6 검토: 기록기 스풀 연결(`9736b23`)이 AC-8과 계약 7절과 같다(안쪽 `try`에서 사실 키를 salt 키로 바꿔 인코딩, 실패는 `tracking recorder analysis_finished artifacts skipped: <클래스>` 한 줄로 낮추고 종료만 기록, `add_terminal` 실패는 099대로 `False`, `artifacts` 없으면 099와 같음, `recorder.py` 직접 import에 `httpx`·`rest`·`sender` 없음, `spool.py`는 1절 허용 import만). 합성 탐침 42건 통과. 문서 정정 없음. T1~T6 완료 — spec-verify를 시작해도 된다.

## 총괄 확정 결정 (2026-12-23, T1 전)

설계 때 열어 둔 Q1~Q5를 총괄이 아래처럼 확정했다. 구현은 이 표를 따른다.

| # | 질문 | 확정 | 105에서의 의미 |
|---|---|---|---|
| Q1 | outbox 스키마 버전을 올리나 | **v2로 올린다** | 계약 2절 그대로(`OUTBOX_SCHEMA_VERSION = 2`, 허용 `0·1·2`). 대안(1 유지)은 버린다 |
| Q2 | v1에서 넘어온 종료 행(스풀 없음)에 나중 사실을 붙이나 | **소급 사실 없음** | 계약 3절 2 그대로 — 종료가 이미 있으면 스풀을 넣지 않는다. 그 Run은 읽기에서 `absent` |
| Q3 | 읽기가 `absent`/`unsupported_version`/`corrupt`일 때 업로드는 | **Z5-Upload로 미룬다.** G-Z5 면제 없음, 필수 artifact가 없을 때 자동 성공 처리 **승인 없음** | 105는 상태를 돌려주기만 한다(계약 6절). 그 상태로 Run을 `finalized`로 끝낼지·artifact 없는 Run을 허용할지는 105가 정하지 않는다 |
| Q4 | 099·101 계약 문서에 105 변경을 반영하나 | **105의 대체 표(계약 9절)만 쓴다.** 선행 스펙 문서 주석은 통합 단계로 미룬다 | 105 태스크는 `specs/` 밖·다른 스펙 문서를 고치지 않는다 |
| Q5 | `stopped` 행의 스풀 보존 | **이 오프라인 단계에서는 `finalized`까지 보존** | 계약 4절 그대로 — `stop`·`record_failure`·`requeue`는 스풀을 지우지 않고 `finalize`만 지운다. 배포 보존 기한·정리는 Z6 |

## 미결 사항

없음. T1~T6은 위 확정 결정과 계약 1~8절만으로 구현할 수 있다.

## 검증 기록

- 날짜: 2026-12-23. 검증자: Claude(Orca 작업자, spec-verify). 커밋 범위 `f53329c..9a3859e`(설계 `ecd2f3e` ~ T6 검토 `9a3859e`, 구현 `9ba1ab7`·`a8db852`·`6c13099`·`ccde0e0`·`9ff3d3c`·`9736b23`).
- 전제: tasks.md T1~T6 체크 모두 완료, 작업 트리 깨끗. `f53329c..HEAD`에서 `specs/105-*` 밖 변경은 태스크 표의 7개 파일뿐(`outbox.py`·`recorder.py`·`spool.py`, `tests/test_tracking_outbox.py`·`test_tracking_spool.py`·`test_tracking_spool_outbox.py`·`tracking_spool_fixtures.py`).
- 백엔드 관문(`PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·동기화·네트워크 없음): `ruff check .` All checks passed, `ruff format --check .` 738 files already formatted, `mypy` Success: no issues found in 103 source files,
  `pytest -q` **1796 passed, 8 deselected**(68.45s), 커버리지 TOTAL 6229문·0 누락·1388분기·0 부분 **100.00%**(필수 100% 도달 — 보고서가 덮인 파일을 생략하므로 `outbox.py`·`spool.py`·`recorder.py` 모두 100%). 105 테스트 57건 통과(`test_tracking_spool.py` 13, `test_tracking_spool_outbox.py` 44), 099 `test_tracking_outbox.py` 44·`test_tracking_recorder.py` 2 무수정(T1 단언 세 개 외) 통과.
  첫 실행(같은 결과 1796 passed·100%)은 098-T17 테스트와 겹쳐 돌아 근거로 쓰지 않고, 총괄의 독점 계산 승인 뒤 다시 돌린 위 수치를 기록한다.
- 프론트엔드: 105는 프론트 변경이 없어 돌리지 않았다. E2E(`8 deselected`, e2e 마커)·브라우저·화면 확인: 해당 없음 — 앱 경로에 연결되지 않은 tracking 모듈이고(Z2 미연결) 작업 지시가 활성화·포트·E2E·실제 서비스를 금지했다. 화면 확인 "해당 없음".

| AC | 테스트(실행·통과 확인) | 결과 |
|---|---|---|
| AC-1 | `test_tracking_spool_outbox.py::test_outbox_schema_v2_adds_the_artifact_spool_table`, `test_tracking_outbox.py`(`user_version == 2`·세 테이블·`user_version=7` 거절) | 통과 |
| AC-2 | `::test_outbox_schema_migrates_v1_rows_unchanged`, `::test_migrated_v1_terminals_have_no_spool`(이전 행 스풀 `None`) | 통과 |
| AC-3 | `::test_add_terminal_stores_the_spool_atomically`[2], `::test_add_terminal_rejects_malformed_spool_documents`[14], `::test_add_terminal_rolls_back_when_the_spool_insert_fails`[2] | 통과 |
| AC-4 | `::test_repeated_terminals_preserve_the_original_spool`, `::test_migrated_v1_terminals_have_no_spool` | 통과 |
| AC-5 | `::test_spool_survives_retries_stops_and_requeue`, `::test_finalize_deletes_the_spool`, `::test_finalize_keeps_the_spool_when_it_cannot_commit`(`finalized` ∩ 스풀 = ∅ 단언 포함) | 통과 |
| AC-6 | `test_tracking_spool.py::test_encode_artifact_facts_is_canonical_ascii`[3], `::test_encode_rejects_facts_that_do_not_match_the_terminal`[6], `::test_encode_runs_the_artifact_privacy_check`, `::test_encode_enforces_the_size_limit`, `::test_spool_module_imports_only_allowed_modules` | 통과 |
| AC-7 | `test_tracking_spool.py::test_decode_artifact_facts_rules`, `test_tracking_spool_outbox.py::test_bundle_regenerates_after_restart_and_retries`[6], `::test_load_reports_absent_unsupported_and_corrupt`[7] | 통과 |
| AC-8 | `::test_recorder_spools_artifacts_under_its_own_key`[3], `::test_recorder_skips_only_the_spool_on_mismatch`[2], `::test_recorder_without_artifacts_matches_099`, `test_tracking_recorder.py`(무수정, `ast` import 금지 검사) | 통과 |

- 계약 대조(코드 직접 읽음): 2절 `OUTBOX_SCHEMA_VERSION = 2`·`_ARTIFACTS` 열 6개·PK/FK·허용 버전 `0·1·2`·거절 문구 불변. 3절 `ARTIFACT_SPOOL_MAX_BYTES`·`ArtifactSpool`·`SpooledArtifacts`(frozen·forbid)·키워드 전용 `artifact_spool`·검사 3개 순서·문구, 종료가 있으면 스풀 미접근, 같은 트랜잭션 삽입(`sha256`·`size_bytes`·`created_ms=now_ms`). 4절 `finalize`의 `_update_owned` 뒤 같은 트랜잭션 삭제 한 줄, 다른 메서드 미접근.
  5절 `build_run_payload` → 대조 6항목 → 압축 정규 JSON → 한도 → `check_artifact_privacy`(`artifact_facts.json`) → 버전 `"1"`, 예외 미포착. 6절 `SpoolStatus` 4값·`SpoolRead`·디코드 규칙 1~4 순서·문구(`from None`), 로더는 `SQLAlchemyError`·빌더 예외를 잡지 않고 스풀을 쓰거나 지우지 않음(규칙 2의 `isascii()` 방어는 T5 검토에서 수용). 7절 시그니처·안쪽 `try`·로그 이름·`add_terminal(..., artifact_spool=spool)`. 1절 import 규칙(`outbox.py`는 `hashlib`만 추가, `spool.py`는 허용 이름만, `recorder.py`는 세 이름만).
  설계 원칙: 이 스펙 diff에 `Any`·`# type: ignore`·맨 컬렉션·문자열 상태 리터럴·`setlister.api` import·구현 하나뿐인 Protocol 없음. 일치.
- 합성 근거: 104 합성 사실 세 개·102 사실과 `tmp_path` 임시 outbox 파일만 썼다. 마이그레이션(v1 → v2 행 바이트 동일), 트랜잭션 롤백(`fail_on` INSERT/DELETE 트리거)과 중복·충돌 보존, 재시도(`TRANSIENT` 2번)와 재시작(엔진 dispose 후 새 엔진, T5 검토 탐침은 별도 프로세스), 확정 시 삭제, 정규 인코딩·개인정보 검사, 기록기 실패 낮추기·`artifacts` 없을 때 099 호환이 모두 위 테스트로 통과했다.
- **G-Z5 유지 확인**: `src/`에서 `analysis_finished(..., artifacts=...)`를 넘기는 곳이 없고(Z2 미연결), `lifecycle.py`·`sender.py`의 `upload_artifacts`는 기본값 `None` 그대로다. 105로 G-Z5는 열리지 않는다.
- 한계: 실제 MLflow·Dev·실제 데이터·E2E·브라우저는 확인하지 않았다(범위 밖·금지). 커버리지는 합성 사실 기준이다. WAL·빈 페이지에 지운 스풀 본문이 잠시 남을 수 있다(`secure_delete` 미사용, 결정 기록의 남는 위험). `stopped` 행 스풀은 `finalized`까지 쌓인다(행 수 × 최대 8 MiB, F3). `specs/README.md` 현황 갱신은 총괄 몫이라 이 커밋에 넣지 않았다(F5).
- 후속 결정(아래 표 그대로): F1 `absent`·`unsupported_version`·`corrupt` 처리(사용자·총괄 결정 전 G-Z5 닫힘), F2 선행 계약 주석, F3 `stopped` 스풀 보존 기한·정리, F4 Dev v1 종료 행 확인, F5 README 행 추가. Z2는 Z5-Upload가 훅을 넘기기 전까지 `artifacts=`를 넘기지 않는다(계약 9절).

## 후속 과제 (105 완료 조건 아님)

| # | 과제 | 담당 / 시점 |
|---|---|---|
| F1 | Z5-Upload가 `absent`·`unsupported_version`·`corrupt`를 어떻게 처리할지. 필수 artifact 없이 Run을 끝내거나 자동 성공으로 보는 처리는 승인되지 않았다 — 별도 결정 없이는 G-Z5를 열지 않는다 | Z5-Upload 설계 → 사용자·총괄 결정 |
| F2 | 099 contract 2·3·4·7절, 101 contract 7절에 "105가 대체" 주석 반영 | 총괄, 통합 단계 |
| F3 | 배포 환경의 `stopped` 행 스풀 보존 기한·정리 CLI(행 수 × 최대 8 MiB) | Z6-Ops, 사용자·총괄 |
| F4 | Dev outbox에 v1 종료 행이 실제로 없는지 확인(Z2가 꺼져 있어 없을 것으로 봄) | 총괄, Dev 조율 때 |
| F5 | `specs/README.md` 현황 표에 105 행 추가 | 총괄(공용 문서) |

## 후속 연동 (이 스펙 밖)

| ID | 105가 남기는 것 | 순서·관문 |
|---|---|---|
| Z5-Upload | `load_artifact_bundle(outbox, key) -> SpoolRead`(`ready` 묶음 / 세 상태) | `ArtifactUpload` 훅 안에서 부른다 → `ready`면 104 11절 순서로 PUT(같은 경로 덮어쓰기, `manifest.json` 마지막), 그 밖은 후속 F1(G-Z5 면제·자동 성공 승인 없음). 실패는 `TrackingTransportError`. 094 Y1 로컬 확인 완료(Y1-local.md), Dev 1 GiB는 G-Z6 |
| Z2-Pipeline | `OutboxRecorder.analysis_finished(..., artifacts=ArtifactFacts)` | 102 사실과 같은 시점에 행을 읽어 사실을 만들고 넘긴다. **Z5-Upload가 훅을 넘긴 뒤에만**(계약 9절). G-Z5 전 Dev 비활성 |
| Z3-AppDB | `tracking_outbox_artifacts`도 `OUTBOX_METADATA` 소속 | 앱 DB로 옮기면 세 테이블이 함께 간다 |
| Z6-Ops | `TrackingOutbox.artifact_spool(key)` | 멈춘 행 조회 CLI가 스풀 유무·크기를 함께 보여준다. 기한·정리(결정 Q5, 후속 F3) |
| G-Z5 | — | Z5-Upload를 로컬 MLflow로 확인한 뒤 연다(104 D3). 105로는 열리지 않는다 |
