---
id: "116"
title: 새 분석 실시간 MLflow 기록 (112 F1·F2·F3 한 묶음 — 훅 구현·등록·artifact 스풀·업로더를 한 변경으로 켬, 기본 꺼짐)
status: Done           # 2026-12-24 spec-verify 통과(Claude). D1~D6·Q3 총괄 확정(007ebc6 그대로), 106 C2 사용자 결정(선택지 1) 뒤 T3. 로컬 런처 opt-in만 — Dev(106 C4·G-Z6)·112 F4 재조정은 완료 조건 밖
milestone: Post-MVP
domains: [ING]
prd: [FR-15, NFR-04, NFR-10]
depends_on: ["089", "099", "101", "102", "104", "105", "106", "108", "109", "110", "111", "112", "113"]
---

# 116 새 분석 실시간 MLflow 기록 (Z2-Live, 112 F1·F2·F3 = 106 C3)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `bbfc990`(115 Done). 설계 커밋 `007ebc6`.
> **확정(2026-12-24, 총괄)**: D1~D6을 `007ebc6` 권고 그대로, Q3 이름 변경(단일 설치 지점·import 경계 단언 유지)을 승인했다. T1·T2의 미결 설계 항목은 **없다**.
> 남은 것은 Q2(106 C2) **사용자 결정** 하나였고, 그것은 **T3에만 걸린 외부 활성화 선행 조건**이었다. **2026-12-24 사용자가 선택지 1로 결정했다**(아래 결정 기록 C2) — T3 범위는 바뀌지 않는다.
> 총괄 배정: 설계 범위로 `src/setlister/pipeline/live_tracking.py`(새)·앱 런처(`scripts/live_tracking.py`, 새)·`src/setlister/api/main.py`를 연다. 이 문서 단계에서는 `specs/116-*` 밖을 바꾸지 않았다.
> **112 F1(훅 구현)·F2(등록)·F3(106 C3 — `artifacts=`와 `artifact_uploads=True`)을 한 스펙에서 함께** 다룬다. 106 C3대로 등록·artifact 스풀·업로더는 **한 커밋(T3)에서만** 켠다. 반쯤 켜진 상태(훅만, 업로더만)는 어떤 커밋에도 없다.
> 106 후속 조건: **C1 통과**, **C2(멈춘 행 폐기·"artifact 없이 끝내기" 방침) 사용자 결정 — 2026-12-24 결정(보존·수동 재시도만) → T3 시작 가능**, C3 = 이 스펙 T3, C4(Dev 1 GiB·배포)는 별도 Dev 관문.
> 정의 출처: 089 3·6·7절, 099 6·9절, 101 3·7절(G-Z5), 102 5·10절, 104 9·11절, 105 6·9절·F1, 106 spec 후속 조건·Z2-Pipeline 행, 108·109 어댑터, 110 B2~B4, 111 5절·`live_analysis_facts`, 112 contract 2~5절·F1~F7, 113 R6·FB-4(`assemble_run` 재사용), 114·115(멈춘 행 조회·requeue, C2 아님).
> 실제 코드: `ingest/pipeline.py`(`AnalysisHooks`·`ANALYSIS_HOOKS`·`fresh_analysis_timer`·`AnalysisTiming`), `ingest/monitor.py`, `api/main.py`, `tracking/{lifecycle,recorder,uploader,sender,outbox,spool,config,keys,payload}.py`, `pipeline/{analysis_snapshot,live_facts,backfill_plan}.py`, `scripts/local_recognition.py`, `deploy/backend.Dockerfile`, `tests/test_architecture.py`·`test_analysis_hooks_isolation.py`·`test_tracking_lifespan.py`·`test_tracking_upload_outbox.py`.

## 배경

112로 새 분석이 `started`·`progress`·`finished`를 알리는 자리가 생겼고, 110·111·113으로 종료된 분석을 102 페이로드·104 artifact 묶음으로 만드는 순수 함수(`read_analysis_snapshot` → `live_analysis_facts` → `assemble_run`)가 있다.
105·106으로 종료 사건과 같은 트랜잭션에 artifact 스풀을 남기고(`OutboxRecorder.analysis_finished(..., artifacts=)`), 전송자가 업로더(`SpoolArtifactUploader`)로 올린 뒤 `finalize`한다.
**그러나 이 셋을 잇는 코드가 없다.** 훅 구현이 없고, `ANALYSIS_HOOKS`는 `None`이며, `api/main.py`는 `artifact_uploads`를 넘기지 않아(기본 `False`) 업로더가 없다.
116은 (1) 잇는 코드를 켜지 않은 채 만들고 증명한 뒤(T1·T2), (2) 등록·업로더를 한 변경으로 켠다(T3, C2 뒤).

### 실제 코드 대조 (읽기 + 합성 probe, 제품 미수정)

저장소 밖 `scratchpad/p116/probe.py`·`probe2.py`(112·111 테스트 도우미, in-memory SQLite, 가짜 시계, 합성 값만)와 코드 읽기로 확인했다.

1. **등록 위치는 런처뿐이다.** `api/*`는 `setlister.pipeline`을 import할 수 없고(`test_architecture.py:182`), `pipeline/*`는 `setlister.api`를 import할 수 없다(`:65`). 그래서 `app.state.tracking`을 읽는 getter와 `uvicorn.run`은 둘 다 import할 수 있는 `scripts/` 런처에 둔다(`local_recognition.py`의 `LOCAL_RECOGNIZER` 선례, 112 F2).
   운영 이미지(`deploy/backend.Dockerfile`)는 `uvicorn setlister.api.main:app`을 바로 띄우고 `scripts/`를 넣지 않는다 → **런처가 있어도 Dev·운영은 그대로 꺼져 있다.** Dev에서 켜려면 CMD·이미지 변경이 필요하고 그것은 C4 관문 몫이다.
2. **`api/main.py`는 `setlister.ingest.pipeline`을 이미 import한다**(`pipeline.DATA_ROOT`). 그래서 lifespan이 `pipeline.ANALYSIS_HOOKS is not None`을 읽어 업로더 여부를 정할 수 있다 — 등록 한 줄이 훅과 업로더를 함께 켠다(D1).
3. **실시간 기록 한 건은 `assemble_run` 그대로 통과한다**(probe). 훅 있는 합성 업로드(정상·부분)의 `finished` 측정 + 새 세션 110 스냅샷 → `live_analysis_facts(registered_ms=started_ms)` → `assemble_run(start_time_ms=started_ms)`이 `artifact_status=ready`, 파일 11개(`manifest.json` 마지막), 105 `encode_artifact_facts` 일치 검사 통과.
   `started` 때 `build_opening_tags(RunContext(LIVE, platform, git_sha, created_ms, registered_ms=started_ms))`가 `plan.opening.tags`와 **같다**(112 4.1절 — `started_ms`가 `timing()`의 첫 단계 시각과 같음).
4. **추출 실패 분석도 기록할 수 있다**(probe2). `classifier_is_stub`은 `process_*_job` 진입(`_begin`)에서 정해져 실패 분석에도 있고, `terminal_ms`도 있다 → `live_analysis_facts` 성공(`failed`, `segment_stage=empty`). `IncompleteTimingError`는 종료 시계 실패 같은 측정 결함에서만 난다.
5. **기록기는 `TrackingRuntime.recorder`뿐이고 소금·`git_sha`는 노출하지 않는다.** `assemble_run`은 32자 키가 필요하고 `RunContext.git_sha`가 필요하므로, 훅은 lifespan과 같은 환경에서 읽은 `TrackingConfig`를 받는다. 기록기는 받은 `artifacts`의 키를 자기 소금으로 다시 넣고(`model_copy`), 여는 사건을 `tags`·`started_at`에서 다시 만든다 → 키가 달라도 스풀 일치 검사는 기록기 기준으로 맞는다.
6. **닫힌 런타임에도 엔진은 다시 연결된다.** `TrackingRuntime.close()`는 `engine.dispose()`만 하고, SQLAlchemy는 그 뒤 쓰기를 새 연결로 받는다. 그래서 훅은 `runtime.closed`를 보고 스스로 건너뛴다(112 F2 "`None`·닫힘이면 건너뜀"). 확인과 쓰기 사이에 닫혀도 쓰기는 outbox에 오래 남을 뿐(다음 시작 때 전송) 잃거나 깨지지 않는다.
7. **업로더가 켜진 전송자는 스풀 없는 종료 행을 `artifacts_absent`로 멈춘다**(106 AC-7, `uploader.py`). 실시간 기록이 스풀 없이 끝나는 경우는 `assemble_run`의 `invalid_input`·`privacy_refused`와 기록기의 스풀 인코딩 실패다. 그 멈춘 행의 폐기·"artifact 없이 끝내기"가 **106 C2**다 — 그래서 T3이 C2 뒤다.
8. **`finished`가 안 불린 분석은 열린 Run으로 남는다.** 송신기는 등록 행에서 Run을 만들고(`_identify`) 종료 사건이 와야 닫는다. 마지막 오디오 삭제 실패(112 R5)·훅 예외·종료와 훅 사이 프로세스 종료·닫힌 런타임이면 MLflow Run이 `RUNNING`으로 남는다. 닫는 것은 112 F4 재조정 몫이다(D4).
9. **훅을 바꾸지 않는 기존 테스트 셋이 활성화를 막고 있다**: `test_analysis_hooks_isolation.py::test_hooks_are_never_registered_and_imports_stay_inside_ingest`(대입 한 곳), `test_tracking_upload_outbox.py::test_app_lifespan_keeps_artifact_uploads_off`(키워드 없음), `test_tracking_lifespan.py` `enabled` fixture의 `capture(environ, *, data_root)`(새 키워드에 `TypeError`).
   T1·T2는 이 셋을 고치지 않고 통과해야 하고(켜지 않음의 증거), T3만 이 셋을 고친다.

## 범위와 완료 조건

T1~T3. **T1·T2는 켜지 않는다**: 새 모듈 `src/setlister/pipeline/live_tracking.py`와 새 테스트만 바꾸고, `src/`·`scripts/` 어디에서도 그 모듈을 import하지 않으며 `ANALYSIS_HOOKS`에 대입하지 않는다. 기존 테스트가 고치지 않은 채 통과한다.
**T3이 켠다(106 C2 결정됨, 2026-12-24)**: 같은 모듈에 `install_live_tracking`, `api/main.py` 한 줄, 새 런처 `scripts/live_tracking.py`, 위 관찰 9의 세 테스트 갱신을 **한 커밋**으로 한다.
합성 입력만으로 RED → GREEN → VERIFY(라인·브랜치 100%)가 완료 조건이다. 실제 MLflow·Dev·포트·실제 데이터·모델·네트워크 없음(가짜 `httpx.MockTransport`).

바꾸지 않는 것: `src/setlister/tracking/*`·`ingest/*`·`db/*`·`segmentation/*`·`recognition/*`, `pipeline/*` 중 새 모듈 밖(`analysis_snapshot.py`·`live_facts.py`·`backfill_plan.py`·108·109 어댑터), `api/*` 중 `main.py` 밖(T3에서도 `main.py` 한 줄뿐), `scripts/*` 중 새 런처 밖, `deploy/`, 의존성·락파일·DB 스키마, `docs/`·`specs/README.md`·선행 스펙 문서, 관찰 9 밖의 기존 테스트·도우미.

## 사용자 스토리

- 운영자로서 런처로 띄운 서버에서 새 분석 하나가 MLflow Run 하나(시작·진행·종료 지표·artifact 묶음)로 남길 원한다.
- 운영자로서 런처 없이 띄운 서버(지금 Dev·운영 이미지)가 지금과 한 글자도 다르지 않길 원한다.
- 사용자로서 기록 쪽 실패(MLflow 장애, outbox 잠김, 사실 검증 실패)가 분석 결과·오디오 삭제·응답·종료를 바꾸지 않길 원한다.
- 운영자로서 훅만 켜져 artifact 없이 `finalized`된 Run이나, 업로더만 켜져 스풀 없이 멈춘 행이 생기지 않길 원한다.

## 요구사항

- R1 (켜지 않는 구현, T1·T2). `live_tracking.LiveTracking(config, *, runtime, session_factory, clock_ms).hooks()`가 112 `AnalysisHooks`를 돌려준다. 이 모듈은 T1·T2에서 어디에도 등록·import되지 않는다(구조 테스트). 기존 테스트 무수정.
- R2 (`started`, 112 F1·102 5절). 런타임이 있고 닫히지 않았으면 새 세션으로 `sources.created_at`·`platform` 한 행을 읽어 `build_opening_tags(RunContext(LIVE, platform, config.git_sha, created_ms, registered_ms=started_ms))`로 `recorder.analysis_started(..., started_at=started_ms)`를 부른다.
- R3 (`progress`). 같은 조건에서 `created_at`만 읽어 `recorder.analysis_progress(..., chunks_done, at=at_ms)`. 분석당 한 번(112 K1).
- R4 (`finished`, 112 F1·F3·113 FB-4). 같은 조건에서 새 세션으로 110 스냅샷 → `as_of_ms = clock_ms()` → 111 `live_analysis_facts(registered_ms=R)` → 113 `assemble_run(start_time_ms=R)` → `recorder.analysis_finished(..., tags=plan.opening.tags, outcome·ended_at·record=plan.terminal, artifacts=plan.artifacts)`.
  `R`은 `timing`의 첫 단계 시각(`download_started_ms`, 없으면 `extract_started_ms`), 둘 다 없으면 `terminal_ms`(D3). 종료 사건과 스풀은 105대로 **한 outbox 트랜잭션**이다(오래 남는 인계).
- R5 (꺼짐·닫힘). `runtime()`이 `None`이거나 `closed`면 세 콜백 모두 DB·outbox·시계를 건드리지 않고 돌아온다. 로그 없음(099 9절 2).
- R6 (실패 격리, NFR-04). 훅은 자기 예외를 잡지 않는다 — 112 R6가 `Exception`을 잡아 `Analysis hook skipped <step> for source <id>` 한 줄로 끝낸다(D6). 기록기 반환값은 무시한다. 분석 상태·커밋·SQL(분석 세션)·오디오 삭제·예외 전파·반환이 훅 없는 측정 실행과 같다.
- R7 (상태 없음·동시성). `LiveTracking`은 생성 뒤 바뀌는 상태가 없다(캐시·잠금 없음). 콜백마다 세션을 열고 닫는다. 두 분석의 콜백이 동시에 돌아도 각자 자기 키의 행만 쓴다(outbox `BEGIN IMMEDIATE`·busy timeout, 099).
- R8 (가림, NFR-10). 읽는 열은 `sources.created_at`·`platform`과 110 스냅샷 열뿐(제목·URL·채널·메모 없음). 로그는 112 문구뿐. outbox 파일·로그·MLflow 요청에 원본 경로·제목·URL·source id가 없다.
- R9 (한 변경 활성화, 106 C3, T3). `install_live_tracking(environ, *, runtime)`이 설정이 유효할 때만 `ingest.pipeline.ANALYSIS_HOOKS`에 대입하고, `api/main.py` lifespan은 `artifact_uploads=pipeline.ANALYSIS_HOOKS is not None`으로 연다. 그래서 훅 ⇔ 업로더가 한 값에서 나온다(D1). 런처는 설정이 없거나 틀리면 서버를 띄우지 않는다(D5).
- R10 (기본 꺼짐, 101 G-Z5). 런처 없이 띄우면(`uvicorn setlister.api.main:app`, Dev 이미지, 기존 테스트) `ANALYSIS_HOOKS is None` → `artifact_uploads=False`, 측정기·콜백 0, 지금과 같다.
- R11 (의존 방향). `live_tracking.py`는 `setlister.api`를 import하지 않는다. `api`·`ingest`·`db`·`tracking`·`segmentation`·`recognition`은 `live_tracking`을 import하지 않는다. T3의 등록은 `live_tracking.py` 한 곳, getter·`uvicorn.run`은 런처 한 곳.

## 수용 기준

- AC-1 (R1, R2, R3, R5, R8 — T1). 합성 업로드·YouTube를 훅 있는 측정기로 돌리면(테스트가 `LiveTracking(...).hooks()`를 측정기에 직접 넘김, 등록 없음) outbox에 그 키의 행 하나가 `start_time_ms=started_ms`·계약 4.1절 태그로 등록되고 진행 사건 하나(`chunks_done` 2 또는 1)가 남는다.
  런타임 `None`·닫힘이면 outbox 파일이 생기지 않고(또는 바뀌지 않고) 앱 DB SELECT가 0이다. 원본 경로·제목 `SECRET`이 outbox 바이트에 없다. `src/`·`scripts/`에 `live_tracking` importer·`ANALYSIS_HOOKS` 대입이 없고 관찰 9의 세 테스트가 무수정 통과한다.
- AC-2 (R4, R6 — T2). 정상·부분·추출 실패·다운로드 실패 분석의 `finished` 뒤 outbox에 종료 사건과 스풀이 함께 있고, 파일을 다시 연 `load_artifact_bundle`이 `ready`이며 그 파일들이 같은 입력의 `assemble_run(...).bundle`과 바이트 단위로 같다. 여는 사건 태그 == `started` 때 등록한 태그(등록 `DUPLICATE`).
  `started`가 없던 분석(첫 단계 시계 실패)은 `start_time_ms = terminal_ms`로 한 번에 등록된다. `timing()` 결함(`IncompleteTimingError`)·스냅샷 읽기 예외·기록기 실패에서 분석 결과·DB·오디오 삭제·예외 전파가 같고 경고는 112 문구 1건뿐이다.
  artifact가 `invalid_input`이면 스풀 없는 종료 사건이 남는다(D2, 이 행은 업로더 아래 `artifacts_absent`로 멈출 행 — T2에서는 업로더를 켜지 않고 상태만 확인).
- AC-3 (R4, R7 — T2). AC-2의 outbox를 `OutboxSender(upload_artifacts=SpoolArtifactUploader(...))`·가짜 MLflow(`ArtifactMlflow`)로 비우면 Run 하나가 `FINISHED`/`FAILED`로 닫히고 업로드 순서가 `manifest.json` 마지막, 저장 바이트 == 묶음, 스풀 삭제, 행 `finalized`. 두 분석을 동시에(`Barrier`) 돌리면 키 둘·각자 사건만.
  분석 도중 런타임을 닫으면 그 뒤 콜백은 쓰지 않는다(열린 Run은 D4 그대로 남음을 확인).
- AC-4 (R9, R10, R11 — T3, 106 C2 결정됨 2026-12-24). `install_live_tracking`이 유효 설정에서만 훅을 넣고(없음·틀림이면 `False`·대입 없음, 이미 있으면 거절), lifespan이 그때만 `artifact_uploads=True`로 연다. 훅 없는 기본 앱은 `artifact_uploads=False`.
  `TestClient(main.app)` 안에서 합성 업로드 하나가 가짜 MLflow에 묶음까지 올라가 `finalized`된다. 런처는 설정 없이 띄우면 `uvicorn.run`을 부르지 않고 종료 코드 2. 구조 테스트가 대입 두 곳(정의·`install_live_tracking`)·main 표현식을 고정한다.

## 범위 밖 (다음 경계)

| 경계 | 내용 | 막는 것 |
|---|---|---|
| 106 C2 | 멈춘 행(`artifacts_*`·`permanent`) 폐기·"artifact 없이 끝내기"·Run `FAILED`/`KILLED` 방침 | **사용자 결정 — 결정됨(2026-12-24, 선택지 1)**: 보존 + 114·115 관리자 수동 재시도만, 폐기·자동 삭제·자동 성공·artifact 없이 끝내기 없음. T3 막지 않음 |
| 106 C4·G-Z6 | Dev 이미지 CMD를 런처로(또는 같은 등록을 하는 진입점), Dev 1 GiB 정상 상태, 운영 outbox 실행 | 별도 Dev 관문 |
| 112 F4 재조정 | lifespan `recover_on_startup` 뒤 최근 종료 분석의 `analysis_finished`를 측정 없이 다시 부름 — 관찰 8의 열린 Run을 닫음. **재시작 복구 요구사항은 116으로 완료되지 않는다**(D4는 미룬 것) | 기간·`run_kind` 결정 |
| 112 F5 자원 | 실제 `ChildUsageReader` | 111 C1·C2 |
| 112 F6 인식 | 093·095·109 배선(`recognition=None` 그대로) | 인식 활성화 금지 |
| 112 F7 청크별 진행 | `process_chunks` 청크별 커밋 | `orchestrator.py` 배정 |
| 113 FB-1 | 소급 `--register` | G-Z5·C2 |
| FU-A | `TrackingRuntime`이 설정(소금·`git_sha`)을 노출해 훅이 환경을 다시 읽지 않게 | `tracking/*` 배정(관찰 5, D1 대안) |

## 결정 기록 (2026-12-24 총괄 확정 — `007ebc6` 권고 그대로, 계약 7절 표)

- D1 활성화 스위치: **lifespan이 `artifact_uploads=pipeline.ANALYSIS_HOOKS is not None`.** 등록 한 줄이 둘을 켜므로 반쪽 상태가 구조상 없다. 대안 (a) 런처가 `main`의 새 모듈 변수도 따로 켬 — 두 대입이라 빠뜨리면 반쪽, (b) 새 환경 변수 — 런처 없이도 업로더만 켜질 수 있음.
- D2 스풀 없는 종료: **종료 사건은 기록하고 스풀은 없이 둔다**(→ 업로더 아래 `artifacts_absent` 멈춤, 증거 보존, 114로 보이고 처리는 C2). 대안: 종료를 건너뜀 — Run이 영원히 열림(관찰 8), 측정 손실.
- D3 등록 시각: **첫 단계 시각, 없으면 `terminal_ms`.** `as_of_ms`로 두면 MLflow 시작이 끝보다 늦다.
- D4 열린 Run: **116은 닫지 않는다 — 복구를 112 F4로 미룬 것이지, 재시작 뒤 열린 Run을 닫아야 한다는 요구사항을 채운 것이 아니다.** T2 테스트는 그 상태(여는 행 + 진행만)를 확인만 하고, 116 Done은 그 요구사항의 완료를 뜻하지 않는다.
- D5 런처: **`scripts/live_tracking.py`, 로컬 opt-in, 설정 없으면 시작 거절(종료 코드 2), 127.0.0.1 기본.** Dev는 C4.
- D6 예외: **훅 안에서 잡지 않고 112 R6 한 곳에서** — 경고 문구·`BaseException` 규칙이 하나다.
- C2(2026-12-24 **사용자 결정**, 선택지 1 — 106 결정 기록과 같음): 중단된 전송(멈춘 행 `artifacts_*`·`permanent`·`attempts_exhausted`)은 스풀·사건·`run_id`를 그대로 **보존**하고, 다시 보내는 길은 **관리자 수동 재시도뿐**(114 조회 → 115 requeue, 115 자격 그대로)이다. 폐기 기능·자동 삭제·자동 성공 처리·artifact 없이 끝내기(`finalize`)는 **만들지 않는다**. T3 범위는 바뀌지 않는다 — D2의 스풀 없는 종료 행은 업로더 아래 `artifacts_absent`로 멈춰 **보존된 채 남고**(114로 보임, 115 자격 그대로), 116은 폐기·끝내기·Run `FAILED`/`KILLED` 코드를 넣지 않는다. Dev 배포(C4·G-Z6)는 사용자가 요청했지만 별도 관문이고, 작업자는 Dev에 접근·조작하지 않는다.
- Q3 isolation 테스트 이름(T3): **`test_hooks_are_registered_only_by_live_tracking_and_imports_stay_inside_ingest`로 바꾼다.** 단언은 넓히지 않는다 — 정의 한 줄 + 설치 지점 **정확히 하나**(`live_tracking.py`의 `install_live_tracking` 안), `ingest/pipeline.py`·`monitor.py`의 import 금지 집합·`finalize_source(timer=)` 한 곳 그대로(계약 6.3).

## 검증 기록 (2026-12-24, Claude spec-verify)

- 커밋 범위: `007ebc6..875de6e`. 구현 커밋 `08158b1`(T1)·`1c06dbc`(T2)·`9cfd71b`(T3), 셋 다 Claude 독립 검토 통과(결함 0건, tasks.md). 검증 시 작업 트리 깨끗함, 제품·테스트 변경 없음.
- `git diff --stat 007ebc6..HEAD`(`specs/`·`.agent-reports/` 제외): 116 몫은 `src/setlister/pipeline/live_tracking.py`(새)·`src/setlister/api/main.py`(lifespan 한 호출)·`scripts/live_tracking.py`(새)·`tests/live_tracking_fixtures.py`·새 테스트 넷·6.3 기존 테스트 셋(`test_analysis_hooks_isolation.py`·`test_tracking_lifespan.py`·`test_tracking_upload_outbox.py`)뿐. 나머지 두 파일(`deploy/compose.mlflow.yaml`·`tests/test_deploy_mlflow_overlay.py`)은 117 T1(`b8a8116`). `tracking/*`·`ingest/*`·`db/*`·`deploy/compose.yaml`·`deploy/backend.Dockerfile`·`pyproject.toml`·`uv.lock`·`docs/` 116 변경 0건.
- 원 로그 대조(`.agent-reports/`): T1 RED `ImportError`(`test_live_tracking_open.py` 수집) → 전체 2712 passed · T2 RED `ImportError`(`test_live_tracking_finished.py`, `AnalysisNotTerminalError`) → 2735 passed · T3 RED `ImportError: install_live_tracking` → 2752 passed(`116-T3-retry-*`). 각 태스크의 ruff·format·mypy·훅 로그는 검토 기록대로.
- 백엔드 VERIFY 한 번(`.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·sync 없음): `ruff check .` All checks passed · `ruff format --check .` 862 files already formatted · `mypy` Success: no issues found in 119 source files ·
  `pytest -q` **2752 passed, 2 skipped, 13 deselected**, 8 warnings(146.13s), Required test coverage of 100% reached — TOTAL 8421문 0 누락·1888분기 0 부분(`live_tracking.py` 80문·18분기, `api/main.py` 52문·6분기, T3 VERIFY와 같은 수치). rc=0.
  - 건너뜀 2건은 기존 Windows 건너뜀(`test_outbox_requeue_backup.py::test_backup_is_owner_only_on_posix`, `test_outbox_requeue_open.py::test_aliased_outboxes_are_refused[symbolic]`)으로 116과 무관. 13 deselected는 기본 마커로 빠진 e2e이고, 이 스펙은 UI가 없어 총괄 지시대로 E2E·프론트엔드를 실행하지 않았다.
- 이름 대조(같은 실행의 `--junitxml`): tasks.md T1(8)·T2(12)·T3(9 + `test_tracking_lifespan.py` 파일 4개) `테스트:` 줄 이름이 모두 실행 목록에 있고 모두 통과, 실패·건너뜀 0.

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `tests/test_live_tracking_open.py` 8개(`test_started_registers_the_opening_with_the_first_stage_time`·`test_progress_records_the_done_chunks_once`·`test_youtube_opening_uses_the_download_time`·`test_absent_or_closed_runtime_touches_nothing`·`test_read_and_write_failures_leave_the_analysis_unchanged`·`test_millisecond_round_trip_is_exact`·`test_opening_carries_no_private_values`·`test_module_is_unregistered_and_imports_stay_in_bounds`) | 통과(8/8) |
| AC-2 | `tests/test_live_tracking_finished.py` 7개(`test_finished_queues_the_terminal_with_its_spool`·`test_failed_analyses_are_recorded_too`·`test_unstarted_analysis_registers_at_its_terminal_time`·`test_as_of_is_read_after_the_snapshot`·`test_fact_failures_skip_the_record_without_touching_the_analysis`·`test_refused_artifacts_keep_the_terminal_without_a_spool`·`test_absent_or_closed_runtime_reads_nothing`) | 통과(7/7) |
| AC-3 | `tests/test_live_tracking_upload.py` 5개(`test_spooled_run_uploads_the_bundle_and_finalizes`·`test_spoolless_terminal_stops_for_c2`·`test_concurrent_analyses_write_only_their_own_rows`·`test_closing_mid_analysis_leaves_the_run_open`·`test_nothing_private_reaches_the_outbox_or_mlflow`) | 통과(5/5) |
| AC-4 | `tests/test_live_tracking_activation.py` 7개(integration — `test_install_needs_a_valid_tracking_configuration`·`test_install_refuses_a_second_installation`·`test_lifespan_uploads_artifacts_only_with_the_hooks`·`test_activated_app_uploads_a_fresh_analysis_end_to_end`·`test_launcher_refuses_to_start_untracked`·`test_launcher_installs_before_serving`·`test_registration_and_upload_switch_live_in_one_place`), `test_tracking_upload_outbox.py::test_app_lifespan_ties_artifact_uploads_to_the_hooks`, `test_tracking_lifespan.py`, `test_analysis_hooks_isolation.py::test_hooks_are_registered_only_by_live_tracking_and_imports_stay_inside_ingest` | 통과 |

- 결정 대조(코드 ↔ 위 테스트·T1~T3 검토 기록): D1 `api/main.py`가 `artifact_uploads=pipeline.ANALYSIS_HOOKS is not None` 한 호출만 바뀜 — 훅·업로더가 한 값에서 나옴 · D2 스풀 없는 종료는 종료 사건만 남기고 업로더 아래 `artifacts_absent`로 멈춤(`test_refused_artifacts_keep_the_terminal_without_a_spool`·`test_spoolless_terminal_stops_for_c2`) · D3 등록 시각 첫 단계 → `terminal_ms`(`test_unstarted_analysis_registers_at_its_terminal_time`) · D4 열린 Run은 닫지 않음(`test_closing_mid_analysis_leaves_the_run_open`, 112 F4 몫 — 재시작 복구 요구사항은 116으로 완료되지 않음) · D5 런처 `scripts/live_tracking.py` 기본 `127.0.0.1`·`workers=1`, 설정 없으면 `parser.error`(종료 코드 2) · D6 훅 안에 `except` 없음, 112 R6 한 곳 · Q3 isolation 새 이름, `ANALYSIS_HOOKS` 대입은 `ingest/pipeline.py:325` 정의와 `live_tracking.py:139` `install_live_tracking` 둘뿐, `src/`·`scripts/`의 `live_tracking` importer는 `scripts/live_tracking.py` 하나. 모두 일치.
- 106 대조: **C2 보존·수동 재시도만** — `live_tracking.py`·런처에 폐기·끝내기(`finalize`)·Run `FAILED`/`KILLED` 코드 없음, 스풀 없는 종료 행은 `artifacts_absent`로 멈춘 채 보존(114 조회·115 requeue 그대로). **C3 opt-in 한 변경** — 등록·`artifacts=` 인계·업로더가 T3 `9cfd71b` 한 커밋에서만 켜지고, 기본 앱(`uvicorn setlister.api.main:app`)은 훅 `None` → `artifact_uploads=False`.
- 계약 대조: 1~6절은 T1~T3 검토에서 문자 그대로 확인(이후 제품 코드 변경 없음). CONTRIBUTING 3.1: 새 클래스 `LiveTracking` 하나, `Any`·`# type: ignore` 없음(mypy 통과), 의존 방향은 구조 테스트가 고정.
- 화면 확인: 해당 없음(UI 없음).
- 이 검증에서 Dev·실제 MLflow·네트워크·포트·`.env`·실제 데이터·모델·E2E·설치는 쓰지 않았다(합성 값만, 탐색 probe 없음).
- 남은 것(116 밖): **106 C4·G-Z6 Dev 관문** — 로컬 런처는 Dev 이미지 CMD(`deploy/backend.Dockerfile:41`)의 `0.0.0.0`·`--root-path /api`·`--proxy-headers`·`--forwarded-allow-ips=*`·`--no-access-log`를 보존하지 않으므로 Dev 이미지 CMD·진입점은 C4에서 따로 정한다. 112 F4 재조정(열린 Run 닫기), FU-A, `specs/README.md` 현황 갱신(총괄, 공용 문서).

## 미결 사항

T1·T2의 미결 설계 항목: **없음**.

| # | 질문 | 누가 | 막는 것 |
|---|---|---|---|
| Q1 | D1~D6 승인 | 총괄 | **확정**(2026-12-24, `007ebc6` 권고 그대로) |
| Q2 | **106 C2** 방침 | **사용자** | **확정**(2026-12-24, 선택지 1 — 결정 기록 C2). T3 범위 변경 없음 → T3 시작 가능 |
| Q3 | 112 isolation 테스트 이름 | 총괄 | **확정** — 위 결정 기록 Q3 |
