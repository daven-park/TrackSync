---
id: "112"
title: 새 분석 훅 자리 (opt-in 측정기 생성·시작·진행·종료 콜백 인계, 기본 꺼짐 — 등록·기록 없음)
status: Done           # 2026-12-23 검증. 훅 등록(런처)·기록기 호출·재조정·활성화는 범위 밖(F1~F7), 101 G-Z5 닫힘
milestone: Post-MVP
domains: [ING]
prd: [FR-15, NFR-04, NFR-10]
depends_on: ["089", "099", "101", "102", "105", "106", "110", "111"]
---

# 112 새 분석 훅 자리 (Z2-Hook, 111 F1·110 B2 a)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `d1dd503`(111 Done).
> 총괄 배정(2026-12-23): 설계 범위로 `src/setlister/ingest/pipeline.py`·`ingest/monitor.py`·`api/main.py`·런처를 A에게 연다. **구현 범위는 `pipeline.py`·`monitor.py` 둘뿐**이고 `api/main.py`·런처는 이 문서에서 자리만 정한다(후속 F1·F2).
> **O1 = (b)·110 B2 = (a)** 유지 — `ingest`·`api`·`db`는 `setlister.pipeline`·(`ingest`는) `setlister.tracking`을 import하지 않는다. 훅은 `ingest`가 정한 콜백 타입이고, 구현·등록은 `ingest` 밖이다.
> 정의 출처: 099 9절, 101 7절(G-Z5), 102 3·5·10절, 105·106 후속 조건 C1~C4, 110 B2~B4, 111 F1·F6·결정 기록과 실제 `ingest/pipeline.py`·`monitor.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`api/routers/jobs.py`·`monitors.py`·`scripts/local_recognition.py`·`tracking/recorder.py`·`lifecycle.py`.
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·선행 스펙 문서는 바꾸지 않았다.

## 배경

111은 측정기(`AnalysisTimer`)와 측정 묶음(`AnalysisTiming`)을 만들었지만 **아무도 측정기를 만들지 않는다**. 그래서 실제 실행에서는 값이 나오지 않는다.
112는 "새 분석이 시작될 때 측정기를 만들고, 커밋 시점마다 바깥에 알리는 자리"를 만든다. 바깥(훅 구현)은 아직 없다 — 모듈 수준 `ANALYSIS_HOOKS`가 기본 `None`이라 **기본 동작은 111과 바이트 단위로 같다**.
훅을 설치하면(테스트만) 새 분석은 측정기를 갖고, 첫 단계 커밋 뒤 `started`, 청크 결과 커밋 뒤 `progress`, 종료 커밋과 오디오 삭제가 끝난 뒤 `finished(source_id, timing)`이 불린다.
훅의 어떤 실패도 분석을 바꾸지 않는다. 재시작 복구 경로는 측정기·훅 없이 지금 그대로 돈다.

### 실제 코드 대조 (읽기 전용 probe, 제품 미수정, 합성 값만)

저장소 밖 임시 스크립트(`scratchpad/p112/probe.py`)와 코드 읽기로 확인했다.

1. **새 분석 진입점은 셋이다.** `api/routers/jobs.py`가 `BackgroundTasks`로 `run_youtube_job`·`run_upload_job`을, `api/routers/monitors.py`가 `run_monitor`를 넣는다. `run_monitor`는 녹화가 끝나면 `finish_monitor` → `process_upload_job`을 부른다.
   **복구 경로는 둘이다.** `resume.reprocess_sources`(`process_upload_job`·`process_chunks`·`finalize_source` 직접 호출)와 `monitor.recover_monitors_on_startup`(`finish_monitor` → `process_upload_job`). 둘 다 `api/main.py` lifespan에서 시작한다.
2. **호출 형태를 기존 테스트가 고정한다.** `tests/test_monitor.py:151`이 `process_upload_job.assert_called_once_with(session, id, recording, processor=processor)`이고 가짜 함수 시그니처가 `processor` 키워드만 받는다. `:268`은 `finish_monitor`의 위치 인자 5개를 푼다.
   그래서 111 T2와 같이 **훅이 없으면 지금과 똑같은 호출 형태**(새 키워드 없음), 측정기가 있을 때만 `timer=`를 넘긴다.
3. **운영 세션은 `autoflush=False`, `expire_on_commit=True`다**(`db/database.py`, probe P1). `replace_chunk_segments`가 직접 `flush`하고 `process_chunks`가 끝에서 한 번 `commit`하므로, 측정기 경로의 `finalize_source`에 도착할 때 구간 행은 모두 커밋돼 있다 — 111 `_read_pre_merge`의 `no_autoflush`는 운영에서 차이가 없고 병합 입력과 같은 집합이다(111 재확인 1).
4. **커밋 뒤 청크 상태를 ORM에서 세면 SELECT가 청크 수만큼 늘어난다**(probe P3: 3청크 → 3 SELECT). `progress`의 완료 수는 DB가 아니라 111 `_TimedExecutor`의 완료 콜백에서 센다(`future.exception() is None` = `process_chunks`가 `DONE`으로 정하는 조건, probe P5).
   `process_chunks`는 `with executor:`를 빠져나가며 `shutdown(wait=True)`(111 `_TimedExecutor`가 안쪽에 넘김)로 작업자를 기다리므로, 그 뒤 `commit`이 끝났을 때 완료 콜백은 모두 돌았다.
5. **`process_chunks`의 커밋은 한 번이다.** 099 9절 3 "청크 결과 커밋 뒤 `analysis_progress`"는 지금 코드에서 분석당 **한 번**이다(`orchestrator.py`를 고치지 않음). 청크별 진행은 후속(F7).
6. **`timing()`은 계약 밖 시계 값에 `ValidationError`를 낸다**(probe P2, 입력은 문구에 없음 — `hide_input_in_errors`). 운영 시계(`time_ns`·`monotonic_ns`)로는 나오지 않지만, 훅 인계는 `timing()`까지 넓게 잡아야 한다(111 재확인 2).
7. **측정기 잠금을 쥔 채 DB를 읽으면 다른 분석의 장부 진입이 막힌다**(probe P4). 111 `_pre_merge`는 `self._lock` 안에서 SELECT를 하고, `_ActivityLedger.enter`는 장부 잠금을 쥔 채 활성 측정기 잠금을 잡는다(잠금 순서 장부 → 측정기). 느린 SELECT 동안 새 분석 시작·끝이 장부 잠금에서 줄을 선다. 112는 읽기를 잠금 밖으로 옮긴다(111 재확인 4).
8. **측정기 있는 `finalize_source`를 `process_*_job` 밖에서 부르는 제품 코드는 없다**(`resume`은 측정기 없이 부름). 그런 호출은 장부에 들어가지 않아(111 4.3절) 자원 겹침을 모른다. 자원 읽기 함수가 없는 지금은 값 영향이 없고, 112는 "그런 호출이 생기지 않음"을 구조 테스트로 지킨다(111 재확인 3, 수정은 후속 FU-3).
9. **훅을 부를 곳은 등록할 곳과 다르다.** `api/main.py`는 `setlister.pipeline`을 import할 수 없고(`tests/test_architecture.py:182`), 110·111 조립은 `setlister.pipeline`에 있다. 그래서 등록은 `LOCAL_RECOGNIZER`처럼 **앱을 import하는 런처**(`scripts/local_recognition.py`가 선례)가 `uvicorn.run` 전에 한다(F2). 기록기는 lifespan이 여는 `app.state.tracking`에서 호출 때 꺼낸다(F1).

## 범위와 완료 조건

T1~T5로 끝난다. 바꾸는 제품 파일은 `src/setlister/ingest/pipeline.py`·`src/setlister/ingest/monitor.py` 둘이다.
테스트는 새 파일 `tests/analysis_hooks_fixtures.py`(도우미)·`tests/test_analysis_hooks.py`·`tests/test_analysis_hooks_finished.py`·`tests/test_analysis_hooks_progress.py`·`tests/test_analysis_hooks_monitor.py`·`tests/test_analysis_hooks_isolation.py`(모두 unit, in-memory SQLite, 가짜 시계)다.
합성 입력만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하고 **기존 테스트(111 테스트 포함)가 고치지 않은 채 통과**하는 것이 완료 조건이다.

바꾸지 않는 것: `ingest/*` 중 `pipeline.py`·`monitor.py` 밖(`orchestrator.py`·`resume.py`·`ffmpeg.py`·`retry.py`·`live.py`), `api/*`(`main.py`·`routers/*` 포함), `db/*`(스키마·마이그레이션 없음), `src/setlister/tracking/*`, `src/setlister/pipeline/*`(110·111 모듈 포함), `segmentation/*`·`recognition/*`, `scripts/*`(런처 포함),
기존 테스트·도우미(`tests/analysis_timing_fixtures.py`·`tests/analysis_snapshot_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, 의존성·락파일·`docs/`·`specs/README.md`.

**112는 기록을 켜지 않는다.** `ANALYSIS_HOOKS`에 값을 넣는 제품 코드·런처가 없고(테스트만 넣는다), 훅 구현(`setlister.pipeline`)·기록기 호출·`analysis_finished(..., artifacts=...)`·`artifact_uploads=True`·실제 자원 읽기 함수·인식 활성화·재조정이 없다. 101 G-Z5는 닫힌 채다.

## 사용자 스토리

- 운영자로서 새 분석이 시작·진행·종료될 때 바깥 기록기가 그 순간을 받을 수 있길 원한다(다음 스펙이 MLflow Run을 연다).
- 운영자로서 기록기를 켜지 않았을 때 분석 경로가 지금과 한 글자도 다르지 않길 원한다.
- 사용자로서 기록 쪽 실패가 분석 결과·오디오 삭제·실패 처리를 바꾸지 않길 원한다.
- 운영자로서 재시작으로 복구된 분석이 새 분석처럼 측정되지 않길 원한다(복구 분석은 측정 결측이 맞다, 111 R6).

## 요구사항

- R1 (꺼짐 기본, 101 G-Z5). `pipeline.ANALYSIS_HOOKS: AnalysisHooks | None = None`. `None`이면 측정기를 만들지 않고, 진입점의 호출 형태·SQL·DB·로그·예외가 111과 같다. 제품 코드와 `scripts/`는 이 값을 대입하지 않는다(구조 테스트).
- R2 (새 분석만, 111 R6). 측정기는 새 분석 진입점 셋에서만 만든다: `run_youtube_job`·`run_upload_job`(진입 때), `run_monitor`(녹화가 끝난 뒤 `finish_monitor`가 **기존 녹화 파일 검사를 통과했을 때만**, `run_monitor`가 넘긴 팩토리로 늦게). 녹화가 없거나 0바이트라 바로 `FAILED`인 경우·`resume.reprocess_sources`·`recover_monitors_on_startup`은 훅이 있어도 측정기 생성(팩토리 호출)·콜백이 0번이다(복구 코드 무변경, 복구는 녹화가 정상이어도 만들지 않음).
  훅은 진입 때 **한 번 읽어** 그 분석 내내 같은 객체를 쓴다(중간에 바꿔도 진행 중 분석은 그대로).
- R3 (`started`, 099 9절 3). 분석의 **첫 단계 커밋 직후**(YouTube `DOWNLOADING`, 업로드·녹화 `EXTRACTING_AUDIO`) 한 번, 그 단계의 측정 시각과 함께 부른다. 그 시각을 재지 못했으면 부르지 않는다. 뒤 단계에서 다시 부르지 않는다.
- R4 (`progress`, 099 9절 3·관찰 5). `process_chunks`가 청크 결과를 커밋하고 돌아온 직후 한 번, 결과가 예외가 아닌 청크 수(`DONE` 수와 같음)와 측정기 시계 시각을 넘긴다. 추가 SQL이 없다. 셀 수 없으면(측정기 팩토리 실패·콜백 등록 실패·시계 실패) 부르지 않는다.
- R5 (`finished`, 099 9절 1·111 F1). 종료 상태 커밋 **그리고** 오디오 삭제(`remove_source_dir`)가 성공한 뒤, 장부에서 나온 다음 한 번 `finished(source_id, timer.timing())`을 부른다. 정상·부분·실패·종료 뒤 삭제 실패 → `FAILED` 재커밋(111 O6) 모두 해당한다.
  마지막 오디오 삭제가 실패하면 부르지 않는다(기록은 후속 재조정 몫, F4). 예외 전파는 훅 호출 뒤 그대로 이어진다.
- R6 (예외 격리, NFR-04). 콜백·`timer.timing()`의 `Exception`은 잡아 경고 한 줄(단계 이름과 source id만)로 끝낸다. 분석 상태·커밋·SQL·오디오 삭제·예외 전파·반환이 훅 없는 측정 실행과 같다. `BaseException`은 잡지 않는다.
- R7 (동시성). 콜백은 그 분석의 작업 스레드에서 동기로 부르고, 부를 때 `pipeline.py`의 어떤 잠금도 쥐지 않는다(측정기·장부). 두 분석의 콜백은 각자 source id·측정만 받는다. 훅 구현은 스레드 안전해야 한다(F1 몫).
- R8 (가림, NFR-10). 콜백 인자는 source id·정수 시각·정수 개수·111 `AnalysisTiming`뿐이다. 세션·ORM 객체·경로·URL·제목·처리 함수 객체를 넘기지 않는다. 로그도 같다.
- R9 (병합 전 읽기, 111 재확인 4). 측정기 `_pre_merge`는 SELECT를 측정기 잠금 **밖**에서 하고 결과만 잠금 안에서 둔다. 읽는 행·SQL·실패 처리는 111 4.2절 그대로다. 잠금 순서(장부 → 측정기)는 바뀌지 않는다.
- R10 (의존 방향, O1 b). `ingest/pipeline.py`·`monitor.py`는 `setlister.pipeline`·`setlister.tracking`·`setlister.api`를 import하지 않는다. 새 import는 표준 라이브러리 `dataclasses`(`dataclass`)뿐이다(`monitor.py`는 새 import 없음). `tests/test_architecture.py`가 그대로 통과한다.

## 수용 기준

- AC-1 (R1, R2). 훅이 없으면 `run_youtube_job`·`run_upload_job`이 `process_*_job`을 지금과 같은 인자로(`timer` 키워드 없음) 부르고 `AnalysisTimer`를 만들지 않으며 SQL이 같다. 훅이 있으면 각 진입점이 그 훅을 가진 측정기를 넘기고, 진입 뒤 `ANALYSIS_HOOKS`를 바꿔도 그 분석은 처음 읽은 훅만 부른다.
- AC-2 (R5, R6). 계약 6.2절 표대로 정상·부분·다운로드 실패·추출 실패·마무리 실패·종료 뒤 삭제 실패(O6)에서 `finished`가 한 번, 커밋된 종료 상태와 지워진 오디오 폴더를 본 뒤(그 순간 새 세션 상태·`DATA_ROOT/<id>` 없음·장부 빔) 불리고, 넘긴 측정이 `timer.timing()`과 같다. 두 번 다 삭제가 실패하면 부르지 않는다.
  콜백 예외·`timing()` `ValidationError`는 분석을 바꾸지 않고 경고 1건이다. 예외 전파 타입이 훅 없는 측정 실행과 같다.
- AC-3 (R3, R4, R6). `started`는 첫 단계 커밋 상태를 본 뒤 그 단계 시각으로 한 번, `progress`는 청크 커밋 뒤 `DONE` 수(2 또는 1)와 시계 값으로 한 번이고 순서는 `started → progress → finished`다. 첫 단계 시계 실패면 `started` 없음, 추출 실패면 `progress` 없음. 훅 있는 실행의 SQL이 훅 없는 측정 실행과 같다.
- AC-4 (R2). `run_monitor`의 녹화 종료는 `finish_monitor`에 측정기 팩토리를 넘기고, 녹화가 정상(있고 0바이트 아님)이면 `finish_monitor`가 그 팩토리로 만든 측정기를 `process_upload_job`에 넘겨 콜백 셋이 불린다. 녹화가 없거나 0바이트라 바로 `FAILED`인 경우는 훅이 있어도 팩토리 호출·측정기 생성·콜백이 0번이고 `FAILED`·알림·폴더 삭제가 지금과 같다. `recover_monitors_on_startup`·`resume.reprocess_sources`는 녹화·오디오가 정상이어도 측정기를 만들지 않고 콜백이 0번이다. 기존 `tests/test_monitor.py`·`test_resume.py`가 그대로 통과한다.
- AC-5 (R7, R8, R9, R10). 두 분석을 동시에 돌리면 각 콜백이 자기 source id·측정만 받는다. 콜백 안에서 `timer.timing()`·장부 진입이 제한 시간 안에 끝난다(잠금 없음). 병합 전 SELECT 도중 다른 스레드의 장부 진입이 끝난다. 콜백 인자 타입이 계약대로이고 `SECRET`이 없다.
  import 집합·`ANALYSIS_HOOKS` 대입 없음·측정기 있는 `finalize_source` 호출 위치가 계약 1절과 같다.

## 범위 밖 (다음 경계)

| 경계 | 내용 | 112와의 접점 | 막는 것 |
|---|---|---|---|
| F1 Z2-Live 훅 구현 (110 B3) | `setlister/pipeline/live_tracking.py`(새): `started` → `build_opening_tags` → `recorder.analysis_started`, `progress` → `analysis_progress`, `finished` → 새 세션으로 110 `read_analysis_snapshot` → 111 `live_analysis_facts` → 102 `build_run_payload` → `analysis_finished(..., artifacts=None)`. 사실·빌드 예외를 넓게 잡음 | `AnalysisHooks`의 세 콜백 타입, 계약 5절 시각 출처 | 총괄 배정(`setlister.pipeline` 새 모듈) |
| F2 등록 (런처) | 앱을 import하는 런처가 `uvicorn.run` 전에 `pipeline.ANALYSIS_HOOKS = …`를 넣고, 기록기는 호출 때 `app.state.tracking`(lifespan이 연 런타임)에서 꺼낸다(`None`·닫힘이면 건너뜀). opt-in 플래그 필요 | `ANALYSIS_HOOKS` | 총괄(런처·`api/main.py` 배정), **101 G-Z5** |
| F3 C3 — artifact 동시 활성화 (106) | `analysis_finished(..., artifacts=...)`와 `api/main.py` `open_tracking_runtime(..., artifact_uploads=True)`를 **한 변경으로** 켬. 104 `ArtifactFacts`를 F1 `finished`에서 같은 스냅샷으로 만든다 | `finished` 시점 | 106 C1(L1 통과, 완료)·**C2(멈춘 행 폐기 방침 사용자 결정, 미결)**·C4(Dev 1 GiB) |
| F4 Z2-Reconcile (110 B4·111 F5) | lifespan에서 `recover_on_startup` 뒤 최근 종료 분석의 `analysis_finished`를 측정 없이 다시 부름. 실시간 기록이 있으면 `CONFLICT`로 첫 기록 유지(102 10절), `finished`가 안 불린 분석(삭제 실패·훅 실패·종료와 훅 사이 종료)은 여기서 처음 기록 | 112는 복구에 측정기·새 타이머를 만들지 않음 | F1·F2, 기간·`run_kind` 결정 |
| F5 자원 관문 (111 F2) | 실제 `ChildUsageReader` 설치 전 장부가 `monitor` 녹화 ffmpeg·`resume` 풀·API 자식을 알아야 함 | `fresh_analysis_timer()`는 읽기 함수를 넘기지 않음 | 111 C1·C2 |
| F6 인식 (111 F7) | 093·095·109 배선 | `LOCAL_RECOGNIZER` 그대로 | 인식 활성화 금지 |
| F7 청크별 진행 | `progress`를 청크 결과마다 부르려면 `process_chunks`가 청크마다 커밋해야 함 | 112는 분석당 한 번 | `orchestrator.py` 배정 |

## 후속 이슈 (112 범위 밖, 따로 다룸)

| # | 이슈 | 근거 | 제안 |
|---|---|---|---|
| FU-1 | 계약 밖 측정 값 하나가 `timing()` 전체를 `ValidationError`로 만든다(111 R7 "검증 예외는 그 값만 `None`"보다 넓음) | probe P2, 111 T1 검토 | 측정기가 값을 넣을 때 칸별로 검증해 그 칸만 비움(111 계약 수정, 총괄). 112는 인계에서 넓게 잡아 분석을 지킴 |
| FU-2 | `autoflush=True` 세션에서 측정기 있는 `finalize_source`를 미flush 구간 행과 함께 부르면 `pre_merge`(no_autoflush)와 병합 입력이 다를 수 있다 | 관찰 3 | 운영 세션은 `autoflush=False`이고 측정기 경로는 커밋 뒤라 영향 없음. 112는 호출 위치를 구조 테스트로 고정. 필요하면 `_pre_merge` 앞 `session.flush()` 대신 호출 위치 제한 유지 |
| FU-3 | `process_*_job` 밖의 측정기 있는 `finalize_source`는 장부에 없다 | 관찰 8 | 자원 읽기(F5) 전에 장부가 측정기 동일성으로 중복 진입을 처리하도록 확장 |

## 결정 기록

- 2026-12-23 설계: 훅은 **콜백 세 개를 담은 불변 값**(`@dataclass(frozen=True, slots=True, kw_only=True) AnalysisHooks`)이다. Protocol을 만들지 않는다(구현이 F1 하나뿐, CONTRIBUTING 3.1). 콜백 타입은 `Recognizer`와 같은 `Callable` 별칭이다.
- 2026-12-23 설계: 훅은 **측정기가 들고 간다**(`AnalysisTimer(hooks=…)`, 기본 `None`). 111이 이미 측정기를 `process_*_job` → `_extract_chunks_and_finish` → `finalize_source`로 넘기므로 시그니처를 더 늘리지 않는다. 훅 없는 측정기(111 테스트)는 콜백이 없다.
  측정과 통지가 한 클래스에 있는 대가는 공개 표면이 아니라 비공개 메서드 셋(`_cleaned`·`_finish`·`_chunks_committed`)이라는 점으로 줄인다.
- 2026-12-23 설계: `finished`는 `process_*_job`의 바깥 `finally`에서 **장부를 떠난 뒤** 부른다. 오디오 삭제 성공은 `_cleaned()` 표시로 알린다. 그래서 정상·실패·O6 모두 한 자리에서 한 번, 마지막 삭제가 실패하면 표시가 없어 부르지 않는다.
- 2026-12-23 설계: `started` 시각은 측정기가 잰 첫 단계 시각을 그대로 넘긴다(새 시계 호출 없음). 그래서 F1의 `registered_ms`·`RunOpening.start_time_ms`가 `finished`의 `timing()`에서 다시 얻는 값과 같다(102 `registered_ms` = `analysis_started` 시각, 같은 여는 사건이 `DUPLICATE`).
- 2026-12-23 설계: `progress`의 완료 수는 `_TimedExecutor` 완료 콜백에서 센다(추가 SQL 0). 이를 위해 111 `_TimedExecutor`는 시작 시계가 실패해도 완료 콜백을 붙인다(그 청크 시간은 지금처럼 비움). 111 측정값은 바뀌지 않는다.
- 2026-12-23 설계: 녹화(`run_monitor`)는 새 분석이다(111 O8). 측정기는 녹화가 끝난 뒤 만든다.
- 2026-12-23 설계 정정(T4 전, AC-4 우선): 계약 3.2절 첫 판은 `run_monitor`가 `finish_monitor` 앞에서 측정기를 바로 만들어(eager) 8.4절 "녹화 없음 + 측정기 → 콜백 0"과 AC-4 "녹화 없으면 측정기를 만들지 않음"이 어긋났다. AC-4를 따른다 — `run_monitor`는 훅이 있을 때 팩토리(`pipeline.fresh_analysis_timer`)만 넘기고, `finish_monitor`가 기존 한 번의 녹화 검사(`exists()`·`stat()`) **뒤** 정상 분기에서만 부른다. 녹화 검사를 두 번 하지 않아 검사 사이 경쟁이 없다. `recover_monitors_on_startup`의 녹화 마무리는 재시작 뒤라 복구로 본다(측정기 없음, 111 R6 "한 프로세스가 처음부터 끝까지"의 보수적 해석).
- 2026-12-23 설계: `api/main.py`·런처는 112에서 바꾸지 않는다. 등록 없이 콜백 자리만 테스트로 증명한다(총괄 지시 "No production registration or actual record emission yet").
- 2026-12-23 총괄 확정: Q1(구현 파일 `pipeline.py`·`monitor.py`, `main.py`·런처 설계만), Q2(`chunks_done` = `DONE`만, 실패 제외), Q3(녹화 복구 = 복구, 측정기 없음) 승인. 아래 "총괄 확정 결정" 표.

## 관찰 (바꾸지 않음, 총괄 참고)

- O9. 훅이 켜지면 측정기 시계 호출 순서에 `progress` 한 번이 끼어든다(구간 단계 뒤·마무리 앞). 111 측정값의 의미는 같다.
- O10. 콜백은 작업 스레드에서 동기로 돈다. F1 구현이 느리면(outbox SQLite 쓰기) `started`·`progress`는 분석을, `finished`는 `BackgroundTasks` 스레드 반환을 늦춘다. 오디오 삭제는 `finished` 앞이라 늦어지지 않는다.
- O11. `monitor`의 "녹화 없음·0바이트 → 바로 `FAILED`"(측정기도 만들지 않음)와 API 단계의 실패(크기 검사 등)는 분석이 시작되지 않아 콜백이 없다. Run이 필요하면 F4 재조정이 다룬다.

## 미결 사항

없음(112 범위). Q1~Q3은 총괄이 2026-12-23 승인했다(아래 "총괄 확정 결정"). **T1~T5를 막는 결정은 없다 — T1부터 순서대로 시작한다.**

C2(멈춘 행 폐기 방침)는 **사용자 결정**으로 계속 열려 있고 112가 아니라 F3·G-Z5를 막는다. 112는 C2를 추정하지 않는다.

## 총괄 확정 결정 (2026-12-23, T1 전)

| # | 질문 | 확정 | 112에서의 의미 |
|---|---|---|---|
| Q1 | 구현 범위 | **승인.** `src/setlister/ingest/pipeline.py`·`ingest/monitor.py`를 A에게 112 태스크 범위 안에서만 배정. `api/main.py`·런처는 **설계만** | tasks.md 수정 파일 그대로(T1~T3·T5 `pipeline.py`, T4 `monitor.py`). `api/*`·`scripts/*` 무변경 |
| Q2 | `progress`의 `chunks_done` | **승인.** 결과가 예외가 아닌 `DONE` 청크 수만 센다(089·099 정의). 실패 청크는 세지 않는다 | contract 4.2절 그대로(완료 콜백의 `future.exception() is None`) |
| Q3 | `recover_monitors_on_startup` 녹화 마무리 | **승인.** `resume`과 같은 복구 — 새 측정기 없음 | contract 3.2절 그대로(`recover_monitors*` 무변경), 8.4절 복구 행 |

- G-Z5·실제 활성화(훅 등록·기록기 호출·`artifact_uploads=True`)는 계속 꺼져 있다. 이 승인은 그 어느 것도 열지 않는다.

## 검증 기록

- 날짜: 2026-12-23 (Claude spec-verify, 통합 브랜치 `integration/backend-tracking`, 총괄이 준 독점 compute 슬롯).
- 커밋 범위: `809f1b9..5e37953` (구현 `e176605`·`1180c02`·`7a87891`·`19d55fa`·`0583088`, 각 태스크 검토 기록 커밋 포함). 제품 변경은 `src/setlister/ingest/pipeline.py`·`monitor.py` 둘뿐, 테스트는 새 파일 6개뿐(`git diff --name-only d1dd503..HEAD` — 그 밖은 이 스펙 문서 셋).
- 환경: `.venv/Scripts`를 PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`. 설치·`uv sync`·모델·네트워크·`.env`·실제 데이터·Dev·포트·e2e·실제 OS 자원 수집 없음, 합성 입력만. 백엔드만 해당(UI 도메인 없음 → 화면 확인 해당 없음).
- 공통 VERIFY(원문):
  - `ruff check .` → `All checks passed!`
  - `ruff format --check .` → `820 files already formatted`
  - `mypy` → `Success: no issues found in 114 source files`
  - `pytest -q` → `2351 passed, 13 deselected, 8 warnings in 93.06s`, `Required test coverage of 100% reached. Total coverage: 100.00%` — TOTAL 7714문 0누락·1728분기 0부분, `ingest/pipeline.py` 420문·82분기 100%, `ingest/monitor.py` 124문·28분기 100%.
- 필수 회귀(tasks.md 공통 16개 파일, `--no-cov`, 무수정): `208 passed`.
- 112 테스트(`pytest --no-cov -v tests/test_analysis_hooks*.py`): `40 passed`.

| AC | 테스트 (모두 `-v`에서 PASSED) | 결과 |
|---|---|---|
| AC-1 | `test_analysis_hooks.py::test_no_hooks_keeps_entry_calls_unchanged[youtube/upload]`, `::test_installed_hooks_give_each_fresh_job_its_own_timer[youtube/upload]`, `::test_fresh_timer_reads_the_hooks_once`, `test_analysis_hooks_finished.py::test_hooks_swapped_mid_job_keep_the_first` | 통과 |
| AC-2 | `test_analysis_hooks_finished.py::test_finished_follows_terminal_commit_and_cleanup[done/partial]`, `::test_failures_finish_once_before_the_error_propagates[download/extract/merge]`, `::test_failed_cleanup_after_terminal_finishes_with_the_recommit`, `::test_failed_final_cleanup_sends_nothing`, `::test_finished_failure_leaves_the_job_unchanged`, `::test_invalid_timing_skips_finished`, `::test_timer_without_hooks_sends_nothing` | 통과 |
| AC-3 | `test_analysis_hooks_progress.py::test_started_once_after_the_first_stage_commit[True/False]`, `::test_progress_after_the_chunk_commit_counts_done_chunks`, `::test_unmeasured_start_or_progress_is_skipped[0-extract/2-progress]`, `::test_chunk_count_survives_a_failed_chunk_clock`, `::test_callback_failures_do_not_stop_the_next`, `::test_hooked_run_issues_the_same_sql`, `::test_failed_future_inspection_does_not_lose_chunk_time` | 통과 |
| AC-4 | `test_analysis_hooks_monitor.py::test_no_hooks_keeps_the_monitor_calls_unchanged`, `::test_recording_end_hands_a_timer_factory_to_finish_monitor`, `::test_finished_recording_builds_the_timer_for_the_upload_job[True/False]`, `::test_recorded_analysis_runs_every_callback`, `::test_missing_recording_has_no_callbacks[4종]`, `::test_recovery_paths_never_time_an_analysis` + 기존 `test_monitor.py`·`test_resume.py`·`test_startup_recovery.py` 무수정 | 통과 |
| AC-5 | `test_analysis_hooks_isolation.py::test_pre_merge_read_does_not_hold_the_timer_lock`, `::test_callbacks_run_without_pipeline_locks`, `::test_concurrent_analyses_get_only_their_own_callbacks`, `::test_callbacks_carry_no_private_values`, `::test_hooks_are_never_registered_and_imports_stay_inside_ingest` | 통과 |

- 계약 대조(`git diff d1dd503..HEAD -- src`를 contract 1~7절과 한 줄씩 비교): 일치.
  - 2절 콜백 타입 셋·`AnalysisHooks`(`frozen`·`slots`·`kw_only`)·`ANALYSIS_HOOKS = None`·`fresh_analysis_timer`(전역 한 번 읽기, 시계·자원 인자 없음), `AnalysisTimer(hooks=…)` 마지막 키워드. 3.1절 `run_*_job` 분기(훅 없으면 `processor` 키워드 하나).
  - 3.2절 **정정판(lazy)**: `run_monitor`는 훅이 있을 때 `timer_factory=pipeline.fresh_analysis_timer`만 넘기고 측정기를 만들지 않음. `finish_monitor`는 기존 녹화 검사 한 줄 그대로(추가 `exists()`·`stat()` 없음), 없음·0바이트 분기는 팩토리 미접근, 정상 분기 `QUEUED` 커밋 다음·`try` 앞에서만 팩토리 호출. `recover_monitors*`·`check_window`·`resume.py` 무변경 → 복구는 측정기 0(111 호환).
  - 4절 콜백 순서: `started`는 `_stage` 첫 호출(첫 단계 `commit()` 직후 자리)에서 `_record_time` 반환값으로(새 시계 없음), `progress`는 `process_chunks` 정상 반환 직후·`finalize_source` 앞, `finished`는 `process_*_job` 바깥 `finally`의 `_ACTIVITY.leave` 다음 → `started → progress → finished`. `_cleaned`는 `remove_source_dir` 정상 반환 직후 두 자리만, 마지막 삭제 실패면 미발송.
  - 6절 실패 격리: 콜백·`timing()`은 `except Exception` + `"Analysis hook skipped %s for source %s"`(`exc_info` 없음), `BaseException` 미포착, 시계 실패는 111 문구 `"progress"`. 7절 `_pre_merge` 코드 그대로(SELECT는 잠금 밖) — 잠금 격리, 잠금 순서 장부 → 측정기 유지.
  - 1절 구조: `src/`·`scripts/`의 `ANALYSIS_HOOKS` 대입은 `pipeline.py:325` 정의 한 줄뿐(**활성화 없음**, `git grep` 확인), 측정기 있는 `finalize_source`는 `_extract_chunks_and_finish` 한 곳, 두 파일 import에 `setlister.pipeline`·`tracking`·`api`·`resource`·`inspect` 없음, 새 import는 `dataclasses.dataclass` 하나, 의존성·락파일·스키마 무변경.
  - CONTRIBUTING 3.1: diff의 추가 줄에 `Any`·`# type: ignore`·`# pragma: no cover`·`model_construct`·Protocol 없음. 새 dataclass는 `AnalysisHooks` 하나.
  - 가림: 콜백 인자는 `int`·`AnalysisTiming`뿐, 경고 문구는 단계 이름과 source id만(`SECRET` 없음, AC-5 테스트).
  - 동시성: 두 분석 동시(`Barrier`) 각자 자기 `sid`·측정만, 콜백 안 `timing()`·장부 진입 `join(5)` 안 완료(AC-5 테스트, T3·T5 검토 탐침으로도 확인).
- 수용한 사소한 차이(동작 무관): `_finish`의 `source_id is None` 조건(타입 좁히기, T2 검토), 계약 docstring·주석 줄바꿈(110자, 문구 동일), 팩토리 예외는 `try` 밖 전파(계약 3.2절 그대로, 실제 팩토리는 실패 경로 없음).
- 화면 확인: 해당 없음(UI 도메인 없음).
- `specs/README.md` 현황·"다음 차례"는 이 작업 범위(공유 문서 수정 금지)에 따라 바꾸지 않았다 — 총괄이 갱신한다.
- 남은 것(112 밖): F1 훅 구현(`setlister/pipeline/live_tracking.py`)과 F2 런처 등록은 **한 스펙에서 함께**, F3은 106 C2 사용자 결정 뒤. **112 Done이어도 기록은 꺼져 있고 101 G-Z5는 닫혀 있다.**
