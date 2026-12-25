---
id: "110"
title: 저장된 분석 결과 스냅샷 (ORM → 102 AnalysisFacts·104 ArtifactFacts)
status: Done           # 2026-12-23 검증. 기록 활성화·Z2 배선은 범위 밖
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099", "101", "102", "104", "105", "106", "108", "109"]
---

# 110 저장된 분석 결과 스냅샷 (Z2 준비 1단계)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `86ef1be`(109 Done).
> 총괄 결정(2026-12-23): **O1 = (b)** Z2 기록 조립은 `ingest` 밖에 두고 `ingest → setlister.pipeline` import는 만들지 않는다(아키텍처 규칙 유지).
> **O2** 카탈로그 해시는 실제로 쓰는 번들에서 검증한 manifest SHA만 넣을 수 있고, 그 전에는 102 결측 의미(`not_measured`) 그대로다. 하드코딩 해시·모델 로딩·비밀 경로·사용자 내용 금지.
> **C1** 로컬 L1 통과. **C2 미결**: 활성화·폐기·자동 성공 없음. 106 조건대로 종료 artifact와 업로더는 나중에 관문을 거친 **한 변경**으로만 켠다.
> 정의 출처: 089 3·7·9절, 099 9절, 101 7절, 102 3~10절, 104 3·4·11절, 105 7절, 108 3절, 109 3절과 실제 ORM(`src/setlister/db/models.py`)·`ingest/pipeline.py`.
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·선행 스펙 문서는 바꾸지 않았다.

## 배경

102·104는 Run 본문과 artifact를 **사실 모델**(`AnalysisFacts`·`ArtifactFacts`)에서 만들고, 108·109는 D·E 결과를 그 사실로 옮기는 어댑터를 만들었다.
남은 Z2의 첫 빈칸은 "앱 DB에 커밋된 분석 결과를 어떻게 읽어 사실로 만드는가"다. 이 일은 세 경로가 똑같이 해야 한다.

- 실시간 종료(Z2-Live): `finalize_source`·실패 경로가 종료 상태를 커밋한 뒤.
- 시작 시 재조정(Z2-Reconcile, 099 9절 4): 종료 커밋과 outbox 기록 사이에 프로세스가 죽은 분석을 다시 기록. 같은 사실이어야 `DUPLICATE`가 된다.
- 소급 등록(Backfill, 089 7절): 읽기 전용 DB에서 과거 분석을 기록.

세 경로가 각자 ORM을 읽으면 같은 분석에서 다른 사실이 나오고(재조정 `CONFLICT`), 원문 필드(제목·URL·채널·메모·곡명)가 새어 나갈 자리가 세 군데 생긴다.
110은 **읽기 한 곳 + 사실 조립 한 곳**을 만든다. 계측(단계 시각·청크 시간·자원·병합 전 구간·인식 집계)은 하지 않으며, 저장되지 않은 값은 102 결측 규칙대로 비운다.

### 실제 코드 대조 (읽기 전용 probe, 제품 미수정, 합성 값만)

저장소 밖 임시 스크립트로 계약 3~5절의 본문을 그대로 구현해 in-memory SQLite(실제 ORM `Base.metadata`)에 합성 행을 넣고 실행했다. `mypy --strict` 통과.

1. **ORM에 남는 것과 남지 않는 것.** 종료 뒤 DB에는 `sources`(상태·플랫폼·길이·`created_at`·`updated_at`), `chunks`(상태·시간·`attempt_count`), 병합 뒤 `segments`, `tracks`, `track_song_suggestions`, `source_loudness`가 남는다.
   단계 시각·청크별 제출→결과 시간·복구 횟수·자원·병합 전 구간·분류기 설정·체크포인트 SHA·인식 모드와 093 집계·095 보고서는 **어디에도 저장되지 않는다**(`finalize_source`는 093을 부르지 않고 `LOCAL_RECOGNIZER`만 쓴다).
2. **`finalize_source`의 커밋 하나**가 병합된 구간·후보 트랙·추천·종료 상태·음량을 함께 쓴다. 종료 뒤 사용자가 바꿀 수 있는 것은 트랙·추천(제목 수정·삭제)뿐이다. 그래서 트랙과 추천 개수는 **한 SELECT**(서브쿼리 outer join)로 읽는다.
3. **구간 단계.** 정상 종료 뒤 구간 행은 모두 `chunk_index IS NULL`(병합 뒤)이다. `finalize_source` 앞에서 실패하면 행이 없다(`empty`). 그 밖의 실패(병합 전 예외)에서는 청크 행(`pre_merge`)이나 섞인 행(`mixed`)이 남을 수 있다 — 096 `Stage`와 같은 판정.
4. **프로토타입 결과.** 계약 6절 S1(부분 실패 YouTube, F1 구간)을 실시간 인자로 조립하면 102 결측 32개 모두 `not_measured`, 소급 인자로는 같은 32개 모두 `not_recorded_at_analysis_time`이고 지표 66개는 두 경우 같다.
   104 부분 결측은 `chunk_wall` 하나뿐이고, `build_artifact_bundle`의 11개 파일 어디에도 합성 비밀 문자열이 없다. 읽기는 SELECT 5개, DML 0개다.
5. **가림.** 열 단위 `select(...)`로 읽어 `sources.title`·`source_url`·`thumbnail_url`·`channel_name`·`user_id`, `chunks.audio_path`, `tracks.title`(값)·`artist`·`note`, 추천의 `song_id`·`title`·`artist`, `users`를 **SQL에 올리지 않는다**. 제목은 `tracks.title IS NOT NULL` 식으로만 읽는다.
6. **시각.** SQLite `DateTime(timezone=True)`는 naive로 돌아온다. 094 `analysis_key`·099 기록기와 같이 naive는 UTC로 본다. 키 계산에 쓰이도록 스냅샷은 `created_at` **원래 datetime**을 그대로 들고, 밀리초 변환은 사실 조립에서 한다.

## 범위와 완료 조건

T1~T3으로 끝난다. 바꾸는 제품 파일은 새 모듈 `src/setlister/pipeline/analysis_snapshot.py` 하나다.
테스트는 새 파일 `tests/analysis_snapshot_fixtures.py`(도우미)·`tests/test_analysis_snapshot.py`·`tests/test_analysis_snapshot_facts.py`·`tests/test_analysis_snapshot_artifacts.py`(모두 unit, in-memory SQLite)다.
합성 행만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.

바꾸지 않는 것: `src/setlister/tracking/*`(102·104·105·106 포함), `src/setlister/pipeline/segment_facts.py`·`segment_audit.py`·`recognition_facts.py`, `src/setlister/recognition/*`, `src/setlister/segmentation/*`,
앱 파일(`ingest/*`·`api/*`·`db/*`), `scripts/*`, 기존 테스트·도우미(`tests/segment_facts_fixtures.py`·`tests/tracking_payload_fixtures.py`·`tests/tracking_artifact_fixtures.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`,
의존성·락파일·`docs/`·`specs/README.md`.

**110은 기록을 켜지 않는다.** 새 함수를 부르는 곳이 없다. 기록기 배선·`analysis_finished(..., artifacts=...)`·`artifact_uploads=True`·앱 설정·인식 활성화가 없고 101 G-Z5는 닫힌 채다.

## 사용자 스토리

- 운영자로서 실시간 종료·재조정·소급이 같은 분석에서 **같은 사실**을 만들길 원한다. 재조정이 첫 기록과 다른 값을 만들면 안 된다.
- 운영자로서 저장되지 않았던 측정값이 0이나 추정값이 아니라 **결측 이유**로 보이길 원한다(실시간 `not_measured`, 소급 `not_recorded_at_analysis_time`).
- 사용자로서 내 영상 제목·URL·채널·트랙 제목·메모·추천 곡명이 추적 기록에 들어가지 않길 원한다.

## 요구사항

- R1 (089 7절, 099 9절 1·4). `read_analysis_snapshot(session, source_id)`는 종료 상태(`done`·`partial`·`failed`)인 분석의 저장 결과를 읽어 `AnalysisSnapshot`을 돌려준다.
  행이 없거나 종료 상태가 아니면 `None`이다. 쓰기·`flush`·`commit`·`rollback`을 하지 않는다(읽기 전용 DB에서도 돈다).
- R2 (NFR-10, 가림). 계약 2절 읽기 열 목록 밖의 열을 SQL에 올리지 않는다. 스냅샷 모델에 원문 필드가 없고 검증 오류에 입력값을 싣지 않는다(`hide_input_in_errors`).
- R3 (일관성). 트랙과 추천 개수는 한 SELECT로 읽는다. 행 순서는 고정(청크 `chunk_index`, 구간·트랙 `(start_time, id)`)이라 같은 DB에서 두 번 읽으면 스냅샷이 같다.
- R4 (102 3절, 결측). `snapshot_analysis_facts`는 저장된 값만 사실에 넣는다. 저장되지 않는 실시간 측정(`stages`·분류기 설정·`chunks.wall_seconds`·`recovery_restarts`·`resource`·`pre_merge`)과 `recognition`은 `None`이다.
  시각·실행 종류·Git SHA·stub 여부·자원 지원 여부는 호출자가 키워드로 준다(시계·환경 변수를 읽지 않는다). 소급 인자로도 102 구조 검사(`backfill facts must not carry live measurements`)를 통과한다.
- R5 (108·102). 구간 사실은 108 `segment_facts(post_merge=…, pre_merge=None, chunks=…, duration_seconds=…, loudness_length=…)`로 만든다. 트랙 사실은 102·104 정의(`kind=song`·`method=segment` 후보, `method=embedding` 자동 제목, 추천 1개 이상, 추천 합, 후보 `confidence`)를 같은 행에서 센다.
- R6 (089 9절, 추정 금지). 저장된 구간이 병합 결과가 아니면(`pre_merge`·`mixed`) 사실을 만들지 않고 `UnmergedSegmentsError`를 낸다. 병합을 다시 하거나 병합 뒤 값으로 간주하지 않는다.
- R7 (104 3·11절). `snapshot_artifact_facts`는 같은 스냅샷과 그 스냅샷으로 만든 `AnalysisFacts`로 `ArtifactFacts`를 만든다. 히스토그램은 092 `score_histogram(후보 confidence)`이고, `analysis_key`는 호출자가 준다(105: 기록기가 salt 키로 바꾼다).
- R8 (NFR-04). 102·104 구조 위반(`ModelId` 밖 모델 이름, 분류기 5종 이상, 범위 밖 음량, 행 한도 초과 등)은 잡지 않고 `pydantic.ValidationError`로 낸다. Z2가 넓게 잡아 Run 또는 artifact만 건너뛴다(분석·오디오 삭제 불변).
- R9 (의존 방향, O1 b). 새 모듈은 `setlister.pipeline` 안에 있고 계약 1절 import만 쓴다. `ingest`·`api`·`db`·`tracking`·`segmentation`·`recognition` 어느 쪽도 새 모듈을 import하지 않는다(기존 아키텍처 검사 그대로).

## 수용 기준

- AC-1 (R1, R2, R3). 계약 6절 S1·S2를 읽은 스냅샷이 6.2절 기대값과 같고, 두 번 읽으면 같다. 비종료 다섯 상태와 없는 id는 `None`이며 SELECT 1개만 낸다.
  읽기 중 캡처한 SQL이 모두 SELECT이고 계약 2절 금지 토큰이 없으며, 세션에 `new`·`dirty`·`deleted`가 없다. 다른 분석의 트랙·추천은 세지 않는다. 스냅샷 JSON에 합성 비밀 문자열이 없다.
- AC-2 (R1, R6). 구간 단계 네 가지(`empty`·`post_merge`·`pre_merge`·`mixed`)가 6.3절대로 판정된다. 음량 JSON의 `bool`·실수·문자열·객체와 범위 밖 트랙 점수는 읽기에서 `ValidationError`이고 오류 문자열에 입력값이 없다.
- AC-3 (R4, R5, R6). S1을 실시간·소급 인자로 조립한 사실이 102 `build_run_payload`에서 6.4절 결측 32개(이유만 다름)와 지표를 만들고, S2는 6.4절 결측 44개를 만든다.
  `pre_merge`·`mixed` 스냅샷은 `UnmergedSegmentsError("stored segments are not a merged result")`, 잘못된 모델 이름·분류기 5종은 `ValidationError`다. `epoch_ms`가 naive를 UTC로, aware를 UTC로 바꾸고 밀리초 미만을 버린다.
- AC-4 (R7, R8). S1(실시간·소급)·S2의 `decide_artifact_missing`이 6.5절과 같고, S1 히스토그램이 칸 8·18에 1개씩이다. `build_artifact_bundle` 11개 파일에 합성 비밀 문자열이 없다.
  범위 밖 음량(101)은 Run 사실은 만들고 artifact 조립에서만 `ValidationError`(오류 문자열에 `101` 없음)다.
- AC-5 (R9). 새 모듈 import가 계약 1절 목록과 같고(`ast`), `ingest`·`api`·`db`·`tracking`·`segmentation`·`recognition`에서 `setlister.pipeline.analysis_snapshot` import가 0건이다. `tests/test_architecture.py`가 그대로 통과한다.

## 범위 밖 (다음 경계)

110이 정하지 않고 다음 스펙·총괄 결정으로 넘기는 것이다. 각 항목은 110 인터페이스를 **그대로 재사용**하는 방향이다.

| 경계 | 내용 | 110과의 접점 | 막는 것 |
|---|---|---|---|
| B1 Z2-Timing | 단계 커밋 시각·청크 제출→결과 시간·복구 횟수·`RUSAGE_CHILDREN`·병합 전 구간 계측, 분류기 설정 상수·체크포인트 SHA | `snapshot_analysis_facts`에 선택 인자(예: 실시간 측정 묶음)를 더해 `None` 자리를 채움. `ingest/pipeline.py` 편집이 필요하고 측정 타입은 `ingest`가 import할 수 있는 곳에 둬야 한다(O1 b) | 총괄 배정(공용 `pipeline.py`) |
| B2 Z2-Hook | 실시간 종료 뒤 누가 110을 부르나. `api`·`ingest`·`db`는 `setlister.pipeline`을 import할 수 없다(아키텍처 검사) | 조립 위치 선택지: (a) `ingest`가 종료 커밋 뒤 부르는 모듈 수준 훅(`LOCAL_RECOGNIZER`와 같은 방식)을 두고 별도 런처가 110 조립을 설치, (b) 새 상위 패키지, (c) 아키텍처 예외 | **총괄 결정** |
| B3 Z2-Lifecycle | 099 9절 1~3 순서(커밋 → 오디오 삭제 → 기록), `analysis_started`·`progress` 시각, 기록기 반환값 무시, 사실·빌드 예외를 넓게 잡음 | 110 함수는 오디오 삭제 **뒤** 불러도 된다(파일을 읽지 않음) | B2 |
| B4 Z2-Reconcile | 시작 시 최근 종료 분석의 `analysis_finished` 재호출(기간, `started_at`, `terminal_ms` 출처 — 실시간 커밋 시각은 저장되지 않음) | 같은 스냅샷 → 같은 사실이면 `DUPLICATE`. 계측이 붙은 첫 기록과 다르면 `CONFLICT`로 첫 기록 유지(102 10절) | B1·B2 |
| B5 Backfill CLI | 089 7절 읽기 전용 DB, `terminal_ms = epoch_ms(updated_at)`, `registered_ms` = 실행 시각, **stub 여부 정책**(`models == ()`는 stub과 "찾은 것 없음"을 구분 못 함) | `run_kind=backfill` 인자로 110 그대로 | 사용자·총괄 결정(stub 정책) |
| B6 인식 | 093 `recognize_candidates`·095 런타임 배선, 109 어댑터 호출, 카탈로그 해시(O2) | `recognition`은 110에서 항상 `None`(102 `not_measured`/`not_recorded_at_analysis_time`) | 인식 활성화 금지(총괄) |
| B7 artifact 키 | `ArtifactFacts.analysis_key`는 형식만 맞으면 기록기가 salt 키로 바꾼다(105 7절). 호출자가 무엇을 넘길지 | `analysis_key` 키워드 인자 | B3 |
| B8 활성화(G-Z5) | `analysis_finished(..., artifacts=...)`와 `artifact_uploads=True`를 한 변경으로, C2(멈춘 행 폐기·artifact 없이 끝내기) 사용자 결정 뒤, Dev는 G-Z6 | 없음(110은 부르는 곳이 없다) | **C2 미결** |

그 밖: Z6 멈춘 행 CLI·폐기, Z3 앱 DB 이전, X6-Eval, 실제 DB·Dev·MLflow·e2e.

## 결정 기록

- 2026-12-23 설계(Claude, 이 스펙): 모듈 위치는 `setlister.pipeline.analysis_snapshot`(O1 b: `ingest` 밖, 108·109 어댑터와 같은 패키지). `ingest`·`api`·`db`는 이 모듈을 import하지 않는다.
- 2026-12-23 설계: 읽기는 ORM **열 단위** `select`다. 엔티티 전체(`session.get(SourceRecord, …)`)를 읽으면 제목·URL·채널이 메모리와 SQL에 올라오므로 쓰지 않는다. 트랙 제목은 `IS NOT NULL` 식으로만 읽는다.
- 2026-12-23 설계: 스냅샷 모델은 기존 행 모델을 재사용한다 — 구간 092 `SegmentSpan`, 청크 096 `ChunkRow`, 트랙 104 `TrackRow`, 단계 096 `Stage`. 새 모델은 `AnalysisSnapshot` 하나다(세 경로가 공유하는 값 묶음).
- 2026-12-23 설계: 음량은 스냅샷에서 `tuple[StrictInt, ...] | None`(개수만 102가 쓰므로 범위 검사는 104 `Loudness`에 맡김). 범위 밖 값은 artifact만 막고 Run은 남는다. 정수가 아닌 값은 손상으로 보고 읽기에서 거절한다.
- 2026-12-23 설계: `pre_merge`·`mixed`는 `UnmergedSegmentsError`로 Run 전체를 건너뛴다. 102에는 "병합 전 값을 병합 뒤 자리에 둠"을 표시할 수단이 없고, 다시 병합하면 089 9절 "추정 금지"에 어긋난다. 정상 경로(`finalize_source` 커밋, 앞단 실패)에서는 생기지 않는다.
- 2026-12-23 설계: 히스토그램은 DB 후보 `confidence`에서 계산한다(089 3절 backfill ✓). 그래서 업로드 실패처럼 후보가 0개면 104 `UPLOAD_FAILED` 고정 입력(`None` → `not_measured`)과 달리 **빈 히스토그램(데이터)**이 된다. 측정된 0개는 결측이 아니다.
- 2026-12-23 설계: `classifier_is_stub`·`resource_supported`·`git_sha`·시각 넷은 호출자 인자다. 110은 시계·환경 변수(`CLASSIFIER_ENV` 포함)·플랫폼을 읽지 않는다. 그 값의 출처는 B1·B4·B5가 정한다.

## 관찰 (바꾸지 않음, 총괄 참고)

- O3. **실패 경로의 부분 커밋.** `process_*_job`의 `except`는 `finalize_source` 중간 예외 뒤에도 세션을 그대로 커밋하므로, 이미 flush된 병합 삭제·삽입이 실패 상태와 함께 남을 수 있다(기존 동작). 110은 남은 행을 그대로 읽고 단계로 판정한다.
- O4. **읽는 동안의 분석 삭제.** 트랙·추천 외의 행은 종료 뒤 바뀌지 않지만, 분석 삭제가 SELECT 사이에 끼면 빈 행을 읽을 수 있다. pysqlite는 SELECT만으로 트랜잭션을 열지 않는다. 남는 위험으로 두고 B3에서 재검토한다.
- O5. **`tracks.as_of`.** 트랙·추천은 읽은 시점 값이다(089 3절 `as_of`). 재조정·소급이 사용자 수정 뒤라면 첫 기록과 달라 `CONFLICT`(첫 기록 유지)가 된다.

## 미결 사항

없음(110 범위). B2(호출 위치)·B5(stub 정책)·B8(C2)은 다음 단계 총괄·사용자 결정이며 T1~T3을 막지 않는다. T1부터 순서대로 시작한다.

## 검증 기록

- 2026-12-23, Claude spec-verify(총괄 배정 단독 계산 슬롯). 커밋 범위 `3375ac9..b1d51b6`(구현 `7fe18bc`·`5a1048f`·`5f470e2`, 설계 `3375ac9`는 `86ef1be` 위).
  환경: `.venv/Scripts`를 PATH 앞에, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`. 설치·네트워크·`.env`·실제 데이터·Dev·포트·E2E 없음, 합성 in-memory 입력만.
- 백엔드 공통 VERIFY(원문): `ruff check .` All checks passed!, `ruff format --check .` 801 files already formatted, `mypy` Success: no issues found in 113 source files,
  `pytest -q` **2263 passed, 13 deselected**(`-m 'not e2e'`), 8 warnings(서드파티·기존 경고, 110 무관), TOTAL 7383문·1652분기 **100%**("Required test coverage of 100% reached").
  e2e는 배정 조건(E2E 금지)에 따라 돌리지 않았다. 110은 API·UI·DB 스키마를 건드리지 않고 부르는 곳이 없으므로 e2e 대상 경로가 없다.
- 수용 기준(`pytest -v` 이름 대조, 110 테스트 33개 모두 통과, 실패·누락 0):

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `test_analysis_snapshot.py::test_s1_snapshot_matches_the_stored_rows`, `::test_reading_twice_gives_the_same_snapshot_and_ignores_other_analyses`, `::test_read_is_select_only_and_never_names_private_columns`, `::test_non_terminal_or_missing_source_is_none_after_one_select`(6), `::test_empty_and_upload_snapshots` | 10 passed |
| AC-2 | `::test_segment_stage_follows_096`(4), `::test_corrupt_rows_raise_without_echoing_input`(6) | 10 passed |
| AC-3 | `test_analysis_snapshot_facts.py::test_live_s1_payload_marks_unstored_measurements_not_measured`, `::test_backfill_s1_payload_has_the_same_values_and_backfill_reasons`, `::test_upload_failure_payload_missing_reasons`, `::test_unmerged_segments_are_refused`(2), `::test_structural_violations_raise_validation_error`, `::test_epoch_ms_reads_naive_as_utc_and_drops_sub_milliseconds` | 8 passed |
| AC-4 | `test_analysis_snapshot_artifacts.py::test_artifact_missing_parts_follow_104`, `::test_rows_and_histogram_come_from_the_snapshot`, `::test_bundle_carries_no_private_text`, `::test_out_of_range_loudness_blocks_only_the_artifact`, `::test_invalid_analysis_key_is_refused` | 5 passed |
| AC-5 | `test_analysis_snapshot.py::test_module_imports_and_dependency_direction`(계약 1절과 `==`), `tests/test_architecture.py` | 1 + 12 passed |

- 계약 대조: `analysis_snapshot.py`가 contract 1~5절 본문·시그니처·docstring과 같다. 읽기 SELECT 5개 순서(소스 → 청크 → 구간 → 트랙+추천 개수 한 SELECT → 음량)·열 목록이 2절과 같고, 원문 열은 `tracks.title IS NOT NULL`로만 나온다.
  사실 조립은 4절 표와 한 줄씩 같다(`StageTimes()`, 분류기 설정·`wall_seconds`·`recovery_restarts`·`resource`·`recognition` None, `segment_facts(pre_merge=None)`). artifact는 5절대로 같은 스냅샷에서 만들고 다시 조립하지 않는다.
  계약에 없는 `session.no_autoflush`는 "flush 금지"를 강화하는 쪽이라 수용(T1 검토). 모듈에 `Any`·`# type: ignore`·`model_construct`·로그·시계·환경 변수·`add`/`flush`/`commit`/`rollback` 없음, 새 Protocol 없음, 새 pydantic 모델은 `AnalysisSnapshot` 하나.
  `86ef1be..HEAD`에서 `tracking/`·`ingest/`·`api/`·`db/`·`segmentation/`·`recognition/`·`scripts/`·`docs/`·`test_architecture.py`·`conftest.py`·기존 도우미 세 개·`pyproject.toml`·`uv.lock`·`specs/README.md` 무변경(`git diff --quiet`).
- 선행 호환(같은 슬롯, `--no-cov`): 096 `test_segment_audit*` 92 passed, 102·104·105·106 `test_tracking_*` 697 passed, 108 `test_segment_facts*` 84 passed, 109 `test_recognition_facts*` 41 passed, `test_architecture.py` 12 passed.
  (109 검증 기록의 `test_architecture.py` 13 passed는 현재 수집 12개와 다르다. 이 파일은 `000b150` 뒤 변경이 없으므로 109 기록의 숫자 오기로 보며 110과 무관하다.)
- 가림·결측·읽기 전용: S1·S2 스냅샷 JSON, Run 페이로드 세 개, artifact 번들 11개 파일 모두 합성 `SECRET` 없음. 캡처 SQL은 모두 SELECT이고 금지 토큰 0건, 읽기 뒤 세션 `new`·`dirty`·`deleted` 빔. 저장되지 않은 측정은 실시간 `not_measured`·소급 `not_recorded_at_analysis_time`(S1 32개, S2 44개)이고 지표는 두 경우 같다.
- 추가 탐침(추적 테스트 아님, `.agent-reports/` git 무시, 제품 미수정, 합성 행만): `.agent-reports/110-verify-probe/test_probe_110_verify.py` 6개 + T3 검토 탐침 `.agent-reports/110-T3-probe` 4개 = **10 passed**.
  (1) T2 집계 빈칸 — S1에 `embedding` 곡(추천 2)과 추천 있는 비후보 `manual` 곡(추천 1)을 더한 스냅샷의 트랙 사실이 계약 4절대로 `candidates 2`·`auto_titled 1`·`with_suggestions 3`·`suggestions_total 6`·`candidate_scores (0.42, 0.9)`(실시간·소급 같음).
  (2) T2 검토에서 추적 테스트를 살아남은 변이체 세 개(`auto_titled=0`, 추천을 후보만 세기, 점수를 모든 트랙에서 세기)를 메모리 복사본에 적용하면 세 개 모두 위 값과 달라진다 — 탐침은 잡지만 **추적 테스트에는 아직 없다**(다음에 테스트를 손볼 때 옮길 후보, 계약 변경 없음).
  (3) `finalize_source` 앞 실패(청크만 있고 구간 없음)는 `empty`로 예외 없이 Run 사실을 만든다. (4) 같은 DB를 두 번 읽으면 스냅샷·페이로드 `==`(재조정 `DUPLICATE` 전제).
- 미활성 확인: `src/`에서 `analysis_snapshot`을 import·호출하는 곳은 모듈 밖 0건(grep). 기록은 켜지 않았고 앱 배선·`artifact_uploads=True`·인식 활성화 없음, 101 G-Z5는 닫힌 채다. B1~B8은 "범위 밖" 표 그대로 총괄·사용자 결정으로 남는다.
- 화면: UI 도메인 없음, 브라우저 확인 대상 아님.
- `specs/README.md` 현황 갱신은 배정 조건(공유 문서 금지)에 따라 하지 않았다. 통합 시 총괄이 110을 Done으로 올린다.
