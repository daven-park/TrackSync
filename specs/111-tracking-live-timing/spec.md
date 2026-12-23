---
id: "111"
title: 실시간 분석 계측 (단계 커밋 시각·청크 제출→결과·병합 전 구간·자원 차이·분류기 설정 → 102 AnalysisFacts)
status: Done           # 2026-12-23 검증. 계측 연결(훅)·재조정·활성화는 범위 밖
milestone: Post-MVP
domains: [ING, SEG]
prd: [FR-15, NFR-04, NFR-10]
depends_on: ["089", "099", "101", "102", "104", "108", "109", "110"]
---

# 111 실시간 분석 계측 (Z2-Timing, 110 B1)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `27a52cd`(110 Done).
> 총괄 배정(2026-12-23): `src/setlister/ingest/pipeline.py`는 A가 이 스펙의 태스크 범위 안에서만 고친다. **O1 = (b)** 유지 — `ingest`·`api`·`db`는 `setlister.pipeline`을 import하지 않고, 사실 조립은 `ingest` 밖(`setlister.pipeline`)에서 한다.
> B2는 (a) "런처가 설치하는 종료 커밋 뒤 훅"을 전제로 설계했지만 **훅 자리·설치·재조정·활성화는 만들지 않는다**(다음 스펙).
> 정의 출처: 089 3·9절, 099 9절, 101 7절, 102 3·5·10절, 108 3절, 110 4절·B1과 실제 `ingest/pipeline.py`·`orchestrator.py`·`resume.py`·`monitor.py`.
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·선행 스펙 문서는 바꾸지 않았다.

## 배경

110은 앱 DB에 **저장된 것**만 사실로 옮기고, 저장되지 않는 실시간 측정은 102 결측(`not_measured`)으로 비웠다.
그 빈칸은 분석이 도는 동안에만 잴 수 있다: 단계 커밋 시각, 청크마다 제출 → 결과 수신 시간, 재시작 복구 횟수, 자식 프로세스 자원, 병합 전 구간, 실제로 적용된 분류기·청크 설정.
111은 이것을 **`ingest/pipeline.py` 안에서 재고**(측정기 `AnalysisTimer`), 측정 묶음 `AnalysisTiming`을 `setlister.pipeline`의 조립 함수가 110 사실의 빈칸에 채운다.
측정기는 기록하지 않고, 아무도 측정기를 만들지 않는다(훅은 다음 스펙). 측정값이 없는 경로(재시작 복구·소급·재조정)는 지금처럼 결측이다.

### 실제 코드 대조 (읽기 전용 probe, 제품 미수정, 합성 값만)

저장소 밖 임시 스크립트(`scratchpad/p111`)로 확인했다.

1. **청크 시간은 `orchestrator.py`를 고치지 않고 잰다.** `process_chunks`는 받은 `executor_factory`로 `submit`하고 `as_completed`로 결과를 받는다.
   `pipeline.py`가 그 팩토리를 감싼 `Executor`(제출 시각을 재고 `add_done_callback`에서 결과 수신 시각을 잼)를 넘기면 실제 `process_chunks` + `ThreadPoolExecutor`에서 청크 2개의 시간이 모두 잡혔다.
2. **110 사실을 다시 검증해 채울 수 있다.** `AnalysisFacts.model_validate(base.model_dump())`가 S1에서 `== base`이고, 단계·청크·분류기 설정·병합 전 구간을 바꿔 넣은 사실이 102 `build_run_payload`를 통과했다(계약 7.3절 값).
   소급 사실에 실시간 측정을 넣으면 102 구조 검사(`backfill facts must not carry live measurements`)가 막는다.
3. **단계 규칙.** 다운로드만 기록되면 뒤 단계는 `not_reached`, 중간 단계가 비면 시간 단위 7개 모두 `inconsistent`(102 5절). 그래서 시계 실패로 빈 단계가 생겨도 측정기는 메우거나 뒤 단계를 지우지 않는다(102가 `inconsistent`로 둔다).
4. **자원은 프로세스 전체 값이다.** `RUSAGE_CHILDREN`은 회수된 모든 자식의 합이고 `ru_maxrss`는 그중 **최댓값**(합이 아님)이다. 같은 앱 프로세스에 다른 분석, 재시작 복구 풀(`resume.py`), 라이브 녹화 ffmpeg(`monitor.py`), API의 yt-dlp·ffprobe 자식이 함께 산다.
5. **재시작 복구는 측정기 없이 돈다.** `resume.reprocess_sources`는 `pipeline.process_upload_job`·`process_chunks`·`pipeline.finalize_source`를 직접 부른다. `run_*_job`(BackgroundTasks 진입점)과 `monitor`의 녹화 종료만 새 분석이다.
6. **시각.** `sources.created_at`은 SQLite `CURRENT_TIMESTAMP`(초 단위 UTC, 잘림)다. 측정 시각은 같은 호스트 시계의 UTC epoch ms(`time.time_ns() // 1_000_000`)라 `created_ms ≤ 첫 시작`은 유지되고 `time.queue_seconds`가 최대 1초 크게 나올 수 있다(102 정의 그대로, 보정하지 않음).

## 범위와 완료 조건

T1~T5로 끝난다. 바꾸는 제품 파일은 `src/setlister/ingest/pipeline.py`(배정)와 새 모듈 `src/setlister/pipeline/live_facts.py` 둘이다.
테스트는 새 파일 `tests/analysis_timing_fixtures.py`(도우미)·`tests/test_analysis_timing.py`·`tests/test_analysis_timing_chunks.py`·`tests/test_analysis_timing_pre_merge.py`·`tests/test_analysis_timing_resource.py`·`tests/test_live_facts.py`(모두 unit, in-memory SQLite, 가짜 시계)다.
합성 입력만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하고 **기존 테스트가 고치지 않은 채 통과**하는 것이 완료 조건이다.

바꾸지 않는 것: `ingest/pipeline.py` 밖의 `ingest/*`(`orchestrator.py`·`resume.py`·`monitor.py`·`ffmpeg.py`·`retry.py` 포함), `api/*`, `db/*`(스키마·마이그레이션 없음), `src/setlister/tracking/*`,
`src/setlister/pipeline/analysis_snapshot.py`·`segment_facts.py`·`segment_audit.py`·`recognition_facts.py`, `src/setlister/segmentation/*`·`recognition/*`, `scripts/*`,
기존 테스트·도우미(`tests/analysis_snapshot_fixtures.py`·`tests/tracking_payload_fixtures.py`·`tests/segment_facts_fixtures.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/README.md`.

**111은 기록을 켜지 않는다.** 측정기를 만드는 제품 코드가 없다(`run_*_job`·`monitor`·`resume`은 그대로). 훅·기록기 배선·`analysis_finished`·artifact·앱 설정·인식 활성화가 없고 101 G-Z5는 닫힌 채다.

## 사용자 스토리

- 운영자로서 한 분석이 단계마다 몇 초 걸렸는지, 청크 하나가 제출부터 결과까지 얼마나 걸렸는지 보고 싶다.
- 운영자로서 병합 전과 뒤의 구간 집계를 비교해 병합 설정이 무엇을 바꿨는지 보고 싶다.
- 운영자로서 재지 않은 값이 0이나 추정값이 아니라 **결측 이유**로 남길 원한다(복구된 분석, 다른 작업과 겹친 자원).
- 사용자로서 계측이 분석 결과·오디오 삭제·실패 처리를 바꾸지 않길 원한다.

## 요구사항

- R1 (102 5절 측정 경계). 측정기가 있으면 `pipeline.py`는 `DOWNLOADING`·`EXTRACTING_AUDIO`·`SEGMENTING` 커밋 **직후**, `finalize_source` **진입** 때, 종료 상태 커밋 **직후·오디오 삭제 전**에 UTC epoch ms(int)를 기록한다.
  종료 커밋이 두 번이면(종료 뒤 오디오 삭제 실패 → `FAILED` 재커밋, 기존 동작) 마지막 커밋 시각이다. 업로드는 다운로드 시각이 없다.
- R2 (102 5절 `chunks.wall`). 청크마다 메인 프로세스에서 **제출 → 결과 수신**(풀 대기 포함)을 단조 시계(`time.monotonic_ns`) 차이로 재서 초(float)로 남긴다. 순서는 제출 순서(= `chunk_index`).
  제출한 청크 모두의 결과가 와야 값이고, 하나라도 빠지면 `None`이다. `orchestrator.py`는 고치지 않는다(팩토리 감싸기).
- R3 (089 3절 "실행 시 코드 상수"). **실제로 적용된** 설정만 남긴다: 청크 길이·겹침은 측정기가 있는 실행에서 `extract_and_chunk`에 키워드로 넘긴 값(호출이 성공해 청크를 만든 뒤. 측정기 없는 실행은 지금처럼 위치 인자 두 개로 부르고 기본값을 쓴다), 작업자 수는 운영 풀 팩토리일 때만, PANNs 임계값·평활은 분류기가 `panns_classifier`이고 `SEGMENTING`에 들어간 뒤, 병합 간격·최소 후보 길이는 `finalize_source`에 들어간 뒤.
  체크포인트 SHA·장치는 남기지 않는다(결측, 범위 밖 F4).
- R4 (089 9절 `pre_merge`). 측정기가 있으면 `finalize_source`가 병합하기 **전에** 그 분석의 구간 행(병합 입력과 같은 집합)을 열 단위 SELECT로 읽어 `SegmentSpan`으로 남긴다. 측정기가 없으면 추가 SELECT가 없다.
- R5 (102 5절 `resource`, 정확성 우선). 읽기 함수(`ChildUsageReader`)를 받은 측정기만 시작·종료 때 자식 자원을 읽는다. CPU 초는 차이, 최대 RSS는 창 안에서 **커졌을 때만** 끝 값(MiB)이고, 아니면 자원 전체가 `None`이다.
  `pipeline.py`가 아는 다른 분석(측정기 유무 무관한 `process_*_job`, 측정기 없는 `finalize_source`)과 창이 겹치면 `None`이다. `pipeline.py` 밖의 자식(F2)은 111이 알 수 없다. 111 제품 코드는 실제 읽기 함수를 설치하지 않는다(F2 관문).
- R6 (102 5절 `recovery.restarts`, 추정 금지). 측정기가 있는 분석은 새 진입점에서 처음부터 끝까지 한 프로세스가 돈 것이므로 `recovery_restarts = 0`이다. 측정기는 재시작 복구 경로에서 만들지 않는다(다음 스펙 규칙). 복구된 분석은 측정기가 없어 `None`(`not_measured`)이다.
  `chunks.retries`는 102 v1대로 항상 결측이다(청크 재시도가 없고 다운로드 재시도 칸이 102에 없다).
- R7 (fail-open, NFR-04). 측정기의 어떤 실패(시계·SELECT·읽기 함수·검증 예외)도 분석 흐름·커밋·상태·오디오 삭제·예외 전파를 바꾸지 않는다. 실패한 측정만 `None`이 되고, 로그는 단계 이름과 source id만 남긴다(값·경로·예외 문구 없음).
- R8 (동시성·격리). 측정기는 분석 하나에 하나다. 청크 콜백은 다른 스레드에서 오므로 측정기 안 상태는 잠금으로 지킨다. 겹침 장부는 프로세스 전역 잠금 하나다. 두 분석의 측정이 섞이지 않는다.
- R9 (110 재사용, O1 b). `live_analysis_facts(snapshot, timing, …)`는 110 `snapshot_analysis_facts(run_kind=LIVE, …)`로 만든 사실의 빈칸만 측정으로 채우고 다시 검증한다. 저장된 값(청크 수·트랙·구간 병합 뒤·음량)은 110 그대로다.
  종료 시각이 없는 측정(`terminal_ms is None`)이나 분류기 미기록은 `IncompleteTimingError`로 사실을 만들지 않는다. 청크 시간 개수가 청크 수와 다르면 `chunks.wall`만 `None`이다.
- R10 (가림, NFR-10). 측정 묶음에는 시각·초·개수·설정 숫자·분류기 함수 이름·구간(라벨·시각·점수·모델)만 있다. 제목·URL·채널·경로·메모·곡명·환경 변수 값이 없다.
- R11 (의존 방향). `ingest/pipeline.py`는 `setlister.pipeline`·`setlister.tracking`을 import하지 않는다. `live_facts.py`는 계약 1절 import만 쓰고, `ingest`·`api`·`db`·`tracking`·`segmentation`·`recognition`은 `live_facts`를 import하지 않는다. `tests/test_architecture.py`·110 AC-5 테스트가 그대로 통과한다.

## 수용 기준

- AC-1 (R1, R6, R7). 가짜 시계로 YouTube·업로드 정상 종료, 다운로드 실패, 추출 실패, `finalize_source` 실패, 종료 뒤 오디오 삭제 실패를 돌린 측정이 계약 7.2절과 같다. 측정기 없는 실행은 기존과 같은 DB·SQL 수·예외다.
  시계가 예외를 내도 분석 상태·오디오 삭제·예외 전파가 측정기 없는 실행과 같고, 해당 시각만 `None`이다.
- AC-2 (R2, R3, R8). 청크 시간이 제출 순서로 단조 시계 차이(초)이고, 실패 청크도 시간이 있으며, 한 청크라도 결과가 없으면 `None`이다. 측정기가 있으면 청크 길이·겹침은 `ffmpeg.extract_and_chunk` 기본값과 같은 상수(600·15)를 키워드로 실제로 넘기고, 호출이 성공한 뒤에만 남는다(추출 실패면 `None`). 측정기가 없으면 호출은 지금과 똑같이 `extract_and_chunk(audio_path, source_dir / "chunks")`(위치 인자 두 개, 키워드 없음)이다. 두 호출 형태 모두 테스트한다. 작업자 수는 운영 팩토리일 때만 2다. 분류기 이름·stub 여부가 7.2절과 같다.
  두 분석을 동시에 돌려도 측정이 섞이지 않는다.
- AC-3 (R4, R7). 병합 전 구간이 병합 입력 행과 같고(`(start_time, id)` 순), SELECT 하나가 추가되며 금지 열이 없다. 측정기 없는 `finalize_source`의 SQL은 그대로다. SELECT 실패·손상 행은 `pre_merge=None`이고 분석은 그대로 끝난다.
- AC-4 (R5, R8). 7.4절 표대로 CPU 차이·RSS 증가·겹침·읽기 실패·지원 안 함이 판정된다(값 또는 `None`, 둘이 함께).
- AC-5 (R9, R10, R11). 110 S1·S2 스냅샷에 7.3절 측정을 채운 사실이 102 `build_run_payload`에서 7.3절 결측·지표·파라미터를 만든다. 빈 측정(`AnalysisTiming(terminal_ms=…, classifier_is_stub=False)`)은 110 사실과 `recovery_restarts=0`만 다르다.
  `pipeline.py` 실제 실행(합성 업로드) → 110 읽기 → 조립이 끝까지 통과하고 JSON에 합성 비밀 문자열이 없다. import 집합·의존 방향이 계약 1절과 같다.

## 범위 밖 (다음 경계)

| 경계 | 내용 | 111과의 접점 | 막는 것 |
|---|---|---|---|
| F1 Z2-Hook (B2 a) | `run_youtube_job`·`run_upload_job`·`monitor` 녹화 종료가 측정기를 만들고, 종료 커밋 → 오디오 삭제 뒤 런처가 설치한 모듈 수준 훅(`LOCAL_RECOGNIZER`와 같은 방식)에 `source_id`·`timer.timing()`을 넘긴다. **`resume`은 측정기를 만들지 않는다**(R6 전제) | `process_*_job(timer=…)`·`finalize_source(timer=…)` | 총괄(`main.py`·`monitor.py`·런처 배정), 101 G-Z5 |
| F2 자원 관문 G-R | Linux 읽기 함수(`getrusage(RUSAGE_CHILDREN)` → `ChildUsage(cpu=utime+stime, max_rss_kib=ru_maxrss)`)를 런처가 넣기 **전에** 겹침 장부가 `monitor` 녹화 ffmpeg·`resume` 풀·API 자식(yt-dlp·ffprobe)을 알아야 한다. 대안: 작업자 안 `RUSAGE_SELF`(orchestrator·segmentation 변경) | `ChildUsageReader`, 겹침 장부 | 총괄·사용자 결정(계약 8절 충돌 C1·C2) |
| F3 102 v2 | 최대 RSS를 "차이"가 아닌 "창 안 최고값(커졌을 때)"으로 분리, 다운로드 재시도 칸, 복구 횟수 영속(DB 스키마) | 결측 이유 그대로 | 102 계약 변경(총괄) |
| F4 체크포인트·장치 | 작업자가 실제로 읽은 체크포인트 바이트의 SHA-256, `panns.py`가 장치 상수를 공개 | `ClassifierFacts.checkpoint_sha256`·`device` 결측 | segmentation 배정 |
| F5 Z2-Reconcile (B4) | 측정 없는 재조정 사실은 첫 기록과 달라 `CONFLICT`(첫 기록 유지, 102 10절) | 110 사실 그대로 | F1 |
| F6 Z2-Lifecycle (B3) | `registered_ms`(= `analysis_started` 시각)·`as_of_ms`·`git_sha`의 출처, 사실·빌드 예외를 넓게 잡음 | `live_analysis_facts` 키워드 | F1 |
| F7 인식 (B6) | 093·095 배선과 109 어댑터 | `recognition`은 111에서도 `None` | 인식 활성화 금지 |
| F8 모듈 분리 | 측정기가 커지면 `ingest/timing.py`로 옮김(`pipeline.py`만 배정이라 지금은 한 파일) | 공개 이름 유지 | 총괄 배정 |

## 결정 기록

- 2026-12-23 설계: 측정기와 측정 묶음은 `ingest/pipeline.py`에 둔다(배정된 파일 하나, O1 b로 `ingest`가 import할 수 있는 곳). 조립은 새 모듈 `setlister.pipeline.live_facts`다.
  110 B1 메모는 `snapshot_analysis_facts`에 선택 인자를 더하는 안이었지만, 그러면 110 AC-5의 정확한 import 집합 테스트를 고쳐야 하므로 **110 모듈은 그대로 두고** 바깥에서 다시 검증해 채운다.
- 2026-12-23 설계: 측정기 인자는 `process_youtube_job`·`process_upload_job`·`finalize_source`의 키워드 `timer: AnalysisTimer | None = None`이다. 기본 `None`이면 동작·SQL이 지금과 같다. `run_*_job`은 111에서 바꾸지 않는다.
- 2026-12-23 설계: 청크 시간은 팩토리 감싸기로 잰다(`orchestrator.py` 무변경). 결과 수신 시각은 future 완료 콜백 시각이다. 제출 순서 = `chunk_index` 순서(`process_chunks`가 받은 목록 순서로 제출).
- 2026-12-23 설계: 청크 설정은 `pipeline.py`에 `CHUNK_SECONDS = 600`·`CHUNK_OVERLAP_SECONDS = 15`를 두고 측정기가 있을 때만 `extract_and_chunk`에 **키워드로 명시해** 넘긴다(기본값과 같아 동작 불변, 측정값 = 넘긴 값). 기본값 반사(`inspect`)는 쓰지 않는다.
- 2026-12-23 T2 재설계(T2 STOPPED 해소): 처음 계약은 측정기 유무와 무관하게 키워드로 부르게 했지만, 기존 `tests/test_resume.py:135` `test_recovery_retries_published_upload`(3건)가 위치 인자 두 개만 기대한다. 기존 테스트를 보존하고 측정기 없는 동작을 정확히 유지하려고 **측정기 없는 호출은 위치 인자 두 개 그대로**, 측정기 있는 호출만 키워드를 넘긴다. 두 형태는 값이 같아 청크·DB·SQL이 같다(AC-1 SQL 동등 유지).
- 2026-12-23 설계: 자원은 "틀린 값보다 결측"이다. 최대 RSS가 커지지 않았거나 겹침이 있으면 자원 전체를 비운다. 실제 읽기 함수는 F2 관문 뒤 런처가 넣는다(제품 코드에 플랫폼 분기 없음, Windows 개발·Linux CI 모두 커버리지 100%).
- 2026-12-23 설계: 체크포인트 SHA·장치는 결측으로 둔다. 메인 프로세스가 지금 경로의 파일을 해시하면 작업자가 읽은 바이트라는 보장이 없고, 장치는 `panns.py` 안의 문자열이라 복사하면 어긋날 수 있다(O2와 같은 "쓰는 것에서 검증한 값만" 원칙).
- 2026-12-23 설계: 병합 전 구간은 측정 묶음에 `SegmentSpan` 그대로 두고, 집계는 조립 때 108 `segment_facts(pre_merge=…)`가 한다(측정기는 계산하지 않음).

## 관찰 (바꾸지 않음, 총괄 참고)

- O6. 종료 커밋 뒤 `remove_source_dir`가 실패하면 기존 `except`가 `FAILED`로 다시 커밋한다. Run 결과가 `failed`가 되고 `terminal_ms`는 두 번째 커밋 시각이다(R1). 고치지 않는다.
- O7. `created_at` 초 단위 잘림으로 `time.queue_seconds`가 최대 1초 크다(배경 6).
- O8. `monitor`의 녹화 → `process_upload_job`은 새 분석이지만 111에서는 측정기가 없다. F1이 측정기를 붙이면 `time.queue_seconds`는 녹화 시간을 포함한다(`created_at`은 녹화 시작 전).

## 미결 사항

없음(111 범위). F1(훅·`monitor`), F2(자원 관문), F3(102 v2)는 총괄·사용자 결정이며 T1~T5를 막지 않는다. T1부터 순서대로 시작한다.

## 검증 기록

- 2026-12-23, Claude spec-verify(총괄 배정 단독 계산 슬롯). 커밋 범위 `3c707d9..07dc483`(설계 `3c707d9`·`dc4ed28`은 `27a52cd` 위, 구현 `9f4b46e`·`4ec1f67`·`76534ad`·`6cef0bd`·`1a9130c`, 검토 기록 5개).
  환경: `.venv/Scripts`를 PATH 앞에, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`. 설치·네트워크·`.env`·실제 데이터·모델·실제 OS 자원 읽기·Dev·포트·E2E 없음, 합성 in-memory 입력만. 원문 로그는 `.agent-reports/111-verify/`(git 무시).
- 백엔드 공통 VERIFY(원문): `ruff check .` All checks passed!, `ruff format --check .` 811 files already formatted, `mypy` Success: no issues found in 114 source files,
  `pytest -q` **2311 passed, 13 deselected**(`-m 'not e2e'`), 8 warnings(기존 경고, 111 무관), TOTAL 7623문·1700분기 **100%**("Required test coverage of 100% reached"). `ingest/pipeline.py` 334문·58분기 100%, `pipeline/live_facts.py` 30문·10분기 100%.
  e2e는 배정 조건(E2E 금지)에 따라 돌리지 않았다. 111은 API·UI·DB 스키마를 건드리지 않고 측정기를 만드는 제품 코드가 없으므로 e2e 대상 경로가 없다.
- 필수 회귀(tasks.md 공통, `--no-cov`, 고치지 않은 기존 11파일): **136 passed**. 110 호환 `test_analysis_snapshot*.py` 33 passed. 선행 102·104~106 `test_tracking_*`·108 `test_segment_facts*`·096 `test_segment_audit*`·109 `test_recognition_facts*` 합계 914 passed.
- 수용 기준(`pytest -rA` 이름 대조, tasks.md에 적힌 111 테스트 30개 모두 실행·통과, 파라미터 포함 48건, 실패·누락 0):

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `test_analysis_timing.py::test_youtube_run_records_each_stage_after_its_commit`, `::test_upload_run_has_no_download_stage`, `::test_failures_end_at_the_failed_commit`(3), `::test_terminal_is_the_last_terminal_commit`, `::test_clock_failure_leaves_the_job_unchanged`, `::test_untimed_run_is_unchanged`, `::test_classifier_identity`(3) (+ 커버리지용 `::test_bad_classifier_metadata_and_terminal_clock_are_isolated`) | 12 passed |
| AC-2 | `test_analysis_timing_chunks.py::test_chunk_wall_is_submit_to_result_in_submission_order`, `::test_failed_chunk_still_has_a_wall_time`, `::test_missing_chunk_result_clears_all_walls`(2), `::test_chunk_settings_are_the_values_passed`(두 호출 형태), `::test_workers_only_for_the_production_factory`, `::test_concurrent_analyses_do_not_mix` | 8 passed |
| AC-3 | `test_analysis_timing_pre_merge.py::test_pre_merge_is_the_merge_input`, `::test_pre_merge_adds_one_select_without_private_columns`, `::test_pre_merge_failure_is_none_and_the_job_finishes`(2), `::test_untimed_finalize_reads_nothing_extra` | 5 passed |
| AC-4 | `test_analysis_timing_resource.py::test_resource_delta_follows_the_contract_table`(7.4 표 7행), `::test_unsupported_platform_never_reads`, `::test_overlapping_analyses_drop_the_delta`, `::test_ledger_is_empty_after_every_run` | 10 passed |
| AC-5 | `test_live_facts.py::test_ts1_fills_every_live_slot`, `::test_ts1_with_resource`, `::test_ts2_upload_failure`, `::test_empty_timing_differs_from_110_only_in_restarts`, `::test_settings_need_the_stage_that_applied_them`(5), `::test_wall_count_mismatch_clears_only_chunk_wall`, `::test_incomplete_or_unmerged_inputs_are_refused`, `::test_real_upload_run_to_payload`, `::test_module_imports_and_dependency_direction` + `tests/test_architecture.py`·110 AC-5 무수정 통과 | 13 passed |

- 계약 대조: 태스크별 Claude 독립 검토(tasks.md 각 COMMIT 줄)에서 계약 2~7절과 글자 대조했고, 이 검증에서 다시 확인한 것:
  - 수정 untimed 호출(dc4ed28): 측정기 없으면 `extract_and_chunk(audio_path, source_dir / "chunks")` 위치 인자 두 개, 측정기 있으면 `chunk_seconds=CHUNK_SECONDS`·`overlap_seconds=CHUNK_OVERLAP_SECONDS` 키워드 뒤 성공 시에만 `_chunk_settings`(`pipeline.py:366-375`). 기존 `tests/test_resume.py` 포함 회귀 136건 무수정 통과.
  - 110 호환: `analysis_snapshot.py`·110 테스트·도우미 무변경, 110 AC-5 import 집합 테스트 통과. 빈 측정 = 110 사실과 `recovery_restarts`만 다름(AC-5 테스트).
  - 시각 순서: 단계는 각 `commit()` 직후, `finalize`는 `merge_stored_segments` 앞 진입, 종료는 마지막 커밋 직후·`remove_source_dir` 앞(T1 검토·YouTube 테스트의 커밋 상태 대조).
  - 실패 동작(fail-open): 시계·SELECT·읽기 함수 예외는 그 값만 `None`, 경고는 단계 이름과 source id만(값·경로·예외 문구 없음, 전체 로그에서 `Analysis timing skipped <단계> for source <id>` 형태만 확인), 상태·커밋·오디오 삭제·예외 전파 불변.
  - 동시성: 측정기 잠금은 저장만 감싸고 시계는 잠금 밖, 장부 잠금 → 측정기 잠금 한 방향(T4 검토), 두 분석 동시 실행 격리·겹침 결측 테스트 통과(`Barrier` 5초 제한).
  - 의존 방향: `pipeline.py` 새 import는 계약 1절 허용 목록과 정확히 같다(`threading`·`time`·`Future`·`Annotated`·`Literal`·pydantic 다섯·`select`·`SegmentRecord`·기존 줄의 `SegmentSpan`), `setlister.pipeline`·`setlister.tracking`·`resource`·`inspect`·`getrusage`·새 `os.environ` 0건. `live_facts.py` import 집합이 계약 1절과 같고 PANNs 상수는 함수 안 import. 6개 패키지에서 `live_facts` import 0건.
  - 가림: 측정 묶음·TS1·TS2·끝까지 페이로드 JSON에 합성 `SECRET` 없음(AC-5·T3·T5 탐침).
  - 금지 토큰: `27a52cd..HEAD`의 `src`·`tests` 추가 줄에 `Any`·`# type: ignore`·`model_construct`·`# pragma: no cover`·`import resource`·`getrusage`·`inspect` 0건. 새 pydantic 모델은 `AnalysisTiming`·`ChildUsage` 둘, 새 Protocol·추상 클래스 없음(`ChildUsageReader`는 계약의 호출 타입 별칭).
  - 범위: `27a52cd..HEAD` 변경 파일은 111 스펙 문서 셋·`ingest/pipeline.py`·`pipeline/live_facts.py`·새 테스트 6개뿐. `orchestrator.py`·`resume.py`·`monitor.py`·`ffmpeg.py`·`retry.py`·`main.py`·`api/`·`db/`·`tracking/`·`segmentation/`·`recognition/`·110 모듈·`scripts/`·`docs/`·`specs/README.md`·`test_architecture.py`·`conftest.py`·기존 도우미 세 개·`pyproject.toml`·`uv.lock` 무변경(`git diff --quiet`).
- 미활성 확인: `src/`에서 `AnalysisTimer(`를 만들거나 `live_facts`·`live_analysis_facts`를 부르는 곳 0건(grep), `run_youtube_job`·`run_upload_job` 본문이 `27a52cd`와 같다. 기록은 켜지 않았고 훅·기록기 배선·실제 자원 읽기 함수·인식 활성화 없음, 101 G-Z5는 닫힌 채다.
- 남은 것(F1 통합 의존): F1(Z2-Hook)이 `run_*_job`·`monitor` 녹화 종료에서 측정기를 만들고 종료 뒤 훅에 `timing()`을 넘겨야 실제 값이 나온다. 그때 다시 볼 것 — `timing()`의 `ValidationError`를 훅이 넓게 잡을 것(T1), `no_autoflush` 전제와 `process_*_job` 밖 측정기 있는 `finalize_source`의 장부 누락(T3·T4), `_pre_merge` SELECT를 측정기 잠금 밖으로 옮길지(T4), `resume`은 측정기를 만들지 않음(R6). 자원은 F2 관문(장부가 `monitor`·`resume`·API 자식을 알아야 함) 전에는 읽기 함수를 넣지 않는다. F3·F4·F6은 범위 밖 표 그대로.
- 화면: UI 도메인 없음, 브라우저 확인 대상 아님.
- `specs/README.md` 현황 갱신은 배정 조건(공유 문서 금지)에 따라 하지 않았다. 통합 시 총괄이 111을 Done으로 올린다.
