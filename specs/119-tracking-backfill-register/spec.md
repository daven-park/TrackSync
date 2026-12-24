---
id: "119"
title: 소급 등록 --register (113 조립 그대로 → 전용 소급 outbox → 099 검색 후 생성 + 106 업로드, 분석 하나)
status: Done           # 2026-12-24 spec-verify 통과(범위 한정, c951896..32dff05). 확정: D1~D8(864a86f 그대로 + C2 경로 분리), D9 = 키 하나만 전송(099 선택적 키 필터), D10 = 소급 전용 명시 재시도(--retry-stopped, 115 스풀 해시 조건부 허용)
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099", "102", "104", "105", "106", "110", "113", "114", "115", "116"]
---

# 119 소급 등록 `--register` (113 FB-1·FB-2·FB-3, 089 7절)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `c951896`(116 Done, G-Z5 = 106 C2 사용자 결정 기록됨).
> 정의 출처: 089 7절(소급 CLI·`{"status":"exists","run_id":…}`), 113 spec 범위 밖 표 FB-1·FB-2·FB-3·계약 1~5절, 099 `TrackingOutbox`·`OutboxSender`(검색 후 생성·재시도·멈춤),
> 105 `encode_artifact_facts`, 106 `SpoolArtifactUploader`·C2 결정(116 결정 기록 C2), 114 `open_outbox_read_only`, 115 `requeue_one`, 116 D1·D2.
> 실제 코드: `pipeline/{backfill,backfill_plan}.py`, `tracking/{outbox,sender,uploader,spool,rest,recorder,lifecycle,outbox_inspect,outbox_requeue}.py`, `tests/{backfill_fixtures,tracking_upload_fixtures,tracking_spool_fixtures}.py`.
> 확정 반영: 설계 `864a86f` 뒤 총괄 결정(D1~D8 확정, C2 경로 분리, D9 변경)으로 spec·contract·tasks를 고쳤다.
> 이 문서 단계에서는 `specs/119-*` 밖을 바꾸지 않았다(제품·테스트·`specs/README.md`·`docs/`·선행 스펙 문서 무수정). 설치·테스트 실행·네트워크·Dev·실제 데이터 없음 — 코드 읽기로만 확인했다.

## 배경

113은 끝난 분석 하나를 읽기 전용 앱 DB에서 실제 등록과 같은 모양(`RunPlan`)으로 조립해 dry-run JSON으로 보여 준다. 실제 등록(FB-1)·중복 키 검사(FB-2)·멱등(FB-3)은 G-Z5(106 C2) 뒤로 미뤘다.
2026-12-24 사용자가 C2를 결정했다(선택지 1: 멈춘 행 보존, 114 조회 → 115 requeue 관리자 수동 재시도만, 폐기·자동 삭제·자동 성공·artifact 없이 끝내기 없음). 116으로 실시간 기록도 켜졌다.
119는 113 조립을 **바꾸지 않고** 그 `RunPlan`을 099 outbox에 넣어 099 송신기의 검색 후 생성과 106 업로더로 MLflow에 올리는 `--register`를 만든다.

### 실제 코드 대조 (읽기만, 제품 미수정)

1. **업로더 없는 송신기는 스풀을 버리고 끝낸다.** `OutboxSender._send_terminal`은 `upload_artifacts is None`이면 업로드를 건너뛰고 `update_run`·`finalized` 태그를 보내며, `TrackingOutbox.finalize`는 같은 트랜잭션에서 스풀 행을 지운다(`outbox.py` `finalize`).
   앱은 추적 설정만 있으면(런처 없이도) `open_tracking_runtime(artifact_uploads=False)`로 송신기를 돌린다(116 D1: 업로더는 훅이 설치될 때만). → 소급 행을 **앱 outbox**에 넣으면 앱 송신기가 artifact 없이 `finalize`할 수 있다 = C2가 금지한 "artifact 없이 끝내기"(D1).
2. **검색 후 생성은 찾은 Run에 그대로 붙는다.** `OutboxSender._identify`는 `find_runs(exp, key)`가 하나라도 돌려주면 `runs[0]`(가장 이른 Run)에 `set_run_id`한다. Run의 `run_kind`를 보지 않는다(`MlflowRun`에 태그 없음).
   실시간과 소급은 키가 같으므로(094 `analysis_key(salt, source_id, created_at)`) 이미 있는 실시간 Run에 소급 종료 기록·artifact가 섞인다(태그 덮어쓰기, 다른 파라미터 값이면 MLflow 400 → `permanent`). → 등록 **전에** 막아야 한다(D2).
3. **`add_terminal`이 멱등·충돌을 이미 판정한다.** 같은 키의 종료 본문이 같으면 `DUPLICATE`, 다르면 `CONFLICT`이고 첫 기록을 유지하며 스풀을 넣지 않는다(본문 비교 뒤 반환). 여는 행은 `_register`가 `DUPLICATE`로 기존 값을 유지한다.
   그러나 소급 사실은 `as_of = registered_at = 실행 시각`이라(113 D6) 두 번째 실행의 본문은 늘 다르다 → 그대로 쓰면 언제나 `CONFLICT`다. 행의 `created_ms`는 첫 `add_terminal`의 `now_ms`이므로 첫 등록 시각을 다시 쓸 수 있다(D3).
4. **113 조립이 그대로 큐에 들어간다.** 113 AC-1이 `READY` 계획의 `encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)` 성공을 보장한다. `add_terminal(opening, terminal, now_ms, artifact_spool)`이 여는 행·종료 사건·스풀을 **한 트랜잭션**에 쓴다.
   기록기(`OutboxRecorder.analysis_finished`)는 여는 사건을 `started_at` datetime에서 다시 만들고 실패를 삼키므로 쓰지 않는다 — 계획을 바꾸지 않고 직접 넣는다.
5. **114 읽기 전용 열기가 있다.** `open_outbox_read_only(path)`는 없는 경로·폴더·DB 아닌 파일을 만들지 않고 `OutboxUnavailableError`, `query_only=ON`. 앱 outbox의 실시간 행 확인에 그대로 쓴다. 표 이름은 `tracking_outbox_runs`.
6. **115 requeue는 outbox 경로를 받지만 스풀 행을 거절한다.** `requeue_one(outbox, key, now_ms=)`는 `permanent`·`attempts_exhausted`로 멈춘 행만 되살린다(`artifacts_*`는 대상 아님 — 보존만).
   그러나 `read_requeue_guard`가 스풀 행이 있으면 `spool_present`로 거절한다(`outbox_requeue.py:180-181`, 115 D8 — 업로더 없는 앱 송신기가 스풀을 지울 수 있어서). 소급 행은 늘 스풀이 있으므로(R6) **115 그대로는 소급 멈춘 행을 되살릴 수 없다**.
   T2 구현 중(`.agent-reports/119-T2.md`, 보관 패치 `119-T2.patch`) AC-2 `test_stopped_rows_are_kept_and_retried_only_by_requeue`가 이 거절로 멈췄다 → D10.
7. **MLflow 쪽 쓰기 전 확인.** `get_or_create_experiment`는 실험이 없으면 만든다(송신기도 같다). `find_runs`는 `ACTIVE_ONLY`·시작 시각 오름차순이다.
8. **113 CLI 구조.** `main`은 `--dry-run`이 없으면 환경·DB 전에 `registration_not_enabled`(10)다. `backfill.py`의 import 집합은 `tests/test_backfill_cli.py::test_cli_module_imports_and_dependency_direction`이 `==`로 고정한다 — `--register`가 들어가면 이 집합 하나만 바뀐다(113 테스트의 다른 단언은 그대로 통과해야 한다).
9. **`drain`은 키를 가리지 않는다.** `OutboxSender.drain(limit=)`은 `run_once`를 되풀이하고, `TrackingOutbox.claim_next`는 기한 된 `pending` 행 중 `next_attempt_ms`·`created_ms`·키 순으로 가장 앞 행을 잡는다.
   → 소급 outbox에 이전에 `queued`로 남은 다른 분석 행이 있으면, 분석 하나를 지정한 `--register`가 그 행을 먼저(또는 함께) 보낸다 = "지정한 분석만 등록" 승인(Dev 분석 1)과 어긋난다(D9).

## 범위와 완료 조건

T1·T2·T3로 끝난다.

- T1 (D9): 099 `TrackingOutbox.claim_next`와 `OutboxSender.run_once`·`drain`에 선택 키워드 `analysis_key: str | None = None` 하나. 주면 그 키 행만 잡고, 안 주면 지금과 같다(재시도·임대 의미 무변경). 테스트 `tests/test_tracking_sender.py`에 하나.
- T2: 새 모듈 `src/setlister/pipeline/backfill_register.py`(등록·보고·명시 재시도 `retry_stopped`)와 `backfill_plan.py`의 `BackfillRefusal`에 이유 다섯 추가. 115 `outbox_requeue.py`에 소급 스풀 조건부 허용(D10, 계약 2.4절 — 기본값 `None`이면 115 그대로). 새 테스트 `tests/test_backfill_register.py`, 도우미 `tests/backfill_fixtures.py`에 덧붙임. 114·115 import 방향 테스트 네 곳(`test_outbox_inspect_{open,cli}.py`·`test_outbox_requeue_{open,cli}.py`)의 `src/` 전역 금지 루프에 `backfill_register.py`의 계약 1절 두 `from` 줄만 정확히 허용(계약 2.5절).
- T3: `src/setlister/pipeline/backfill.py`에 `--register`·`--outbox`·`--retry-stopped`·`transport` 인자·종료 코드. 새 테스트 `tests/test_backfill_register_cli.py`, 113 테스트 `tests/test_backfill_cli.py`의 import 집합 한 곳, 도우미 상수 `REGISTER_IMPORTERS` 값 하나.

합성 입력만으로 RED → GREEN → VERIFY(라인·브랜치 100%)가 완료 조건이다. 가짜 MLflow는 `httpx.MockTransport`(`tracking_upload_fixtures.ArtifactMlflow`). 실제 DB·Dev·MLflow·네트워크·포트·`.env`·모델 없음.

바꾸지 않는 것: `src/setlister/tracking/*` 전부(099·105·106·114·115 포함) — 예외는 T1의 `outbox.py` `claim_next`·`sender.py` `run_once`·`drain` 선택 키워드 하나(기본 경로 동작 무변경)와 T2의 `outbox_requeue.py` 소급 스풀 조건(계약 2.4절: 상수 하나·거절 이유 하나·종료 코드 하나·선택 키워드 `spool_sha256` — 기본 `None`이면 115 가드·CLI·백업 동작 무변경, 115 CLI는 이 키워드를 넘기지 않음), `pipeline/analysis_snapshot.py`·`live_facts.py`·`live_tracking.py`, `backfill_plan.py`의 `BackfillRefusal` 밖(`assemble_run`·`backfill_plan`·`render_*` 무수정), `ingest/*`·`api/*`·`db/*`·`scripts/*`·`deploy/*`, 의존성·락파일, `docs/`·`specs/README.md`·선행 스펙 문서, 위에 적지 않은 기존 테스트·도우미(114·115 도우미 `outbox_inspect_fixtures.py`·`outbox_requeue_fixtures.py` 포함).
**dry-run은 바이트 단위로 그대로다**(113 AC-1~5 무수정 통과).

## 사용자 스토리

- 운영자로서 끝난 분석 하나를 명시적 `--register`로 MLflow Run 하나(원래 시각·결측 이유·artifact 묶음)로 올리고 싶다.
- 운영자로서 같은 명령을 다시 실행해도 Run이 하나뿐이고, 그 사이 트랙을 고쳤어도 첫 기록이 바뀌지 않길 원한다.
- 운영자로서 이미 실시간으로 기록된 분석(앱 outbox 행 또는 MLflow Run)에 소급 기록이 섞이지 않길 원한다.
- 운영자로서 실패한 전송이 버려지거나 artifact 없이 끝나지 않고 보존되어, 114로 보고 내가 명시적으로 `--retry-stopped`를 줄 때만(115 백업·자격·트랜잭션 검사를 거쳐) 같은 사실·같은 스풀로 다시 보내길 원한다.
- 사용자로서 내 제목·URL·채널·메모·트랙 원문·경로가 출력·outbox·MLflow 어디에도 나오지 않길 원한다.

## 요구사항

- R1 (명시적 등록, D7). `--register --outbox PATH`가 있을 때만 쓴다. `--dry-run`과 함께·`--outbox` 없이·`--register` 없이 `--outbox`·`--register` 없이 `--retry-stopped`·URL 형식 `--outbox`는 `usage`(64)이고 아무것도 읽지 않는다. 둘 다 없으면 113대로 `registration_not_enabled`(10).
- R2 (앱 DB 읽기 전용, 113 R1·R2). 앱 DB는 113 `open_read_only`·짧은 읽기 트랜잭션으로만 읽고 쓰지 않는다. 실행 뒤 앱 DB 바이트·폴더 목록이 같다.
- R3 (113 조립 재사용). 계획은 113 `backfill_plan(snapshot, analysis_key=, registered_ms=)` 그대로다. 113의 모든 거절(2·3·4·5·6·7·8)이 등록에서도 같은 코드로 나온다.
- R4 (실시간 보호, D2). 앱 outbox(`--outbox`)를 114 읽기 전용으로 열어 같은 키 행이 있으면 `live_run_exists`(11) — 소급 outbox를 만들지 않고 네트워크를 쓰지 않는다. 첫 등록 전에 MLflow `find_runs`가 Run을 돌려주면 `exists`(0, 089 7절) — outbox에 행을 쓰지 않는다.
- R5 (전용 소급 outbox, D1). 행은 앱 outbox와 같은 폴더의 `backfill-outbox.db`(099 엔진·스키마)에만 쓴다. 그 파일은 이 CLI만 비우고, 비울 때 송신기는 늘 `SpoolArtifactUploader`를 단다.
- R5a (경로 분리, C2). 쓰기로 여는 일(099 엔진 생성) **전에** 소급 outbox 경로가 앱 outbox나 원본 앱 DB와 같은 파일이면 `outbox_unavailable`이다 — 같은 경로, 심볼릭 링크(가리키는 대상이 무엇이든, 끊긴 링크 포함), 하드 링크(`samefile`) 모두. 이때 어떤 파일도 만들거나 바꾸지 않는다.
- R6 (한 트랜잭션 인계, 105). 첫 등록은 `artifact_status == ready`이고 스풀 인코딩이 성공할 때만 `add_terminal(plan.opening, plan.terminal, now_ms=registered_ms, artifact_spool=spool)` 한 번으로 여는 행·종료 사건·스풀을 함께 쓴다. 아니면 `artifacts_unavailable`(9)이고 아무 행도 쓰지 않는다(D4).
- R7 (멱등·충돌, D3). 소급 outbox에 같은 키 행이 있으면 `registered_ms = 행.created_ms`로 계획을 다시 만들어 `add_terminal`에 넣는다 — 같은 사실이면 `duplicate`, 바뀌었으면 `conflict`이고 어느 쪽이든 첫 기록이 유지된다. 재실행은 새 Run·새 행을 만들지 않는다.
- R8 (전송, 099·106, D9). 행이 `pending`이면 같은 실행에서 `OutboxSender(..., upload_artifacts=SpoolArtifactUploader(...)).drain(limit=20, analysis_key=key)`로 **지정한 분석 행만** 보낸다. 소급 outbox의 다른 행(기한이 됐어도)은 잡지도 보내지도 바꾸지도 않는다. 결과는 행 상태로 보고한다: `finalized` → `registered`(0), `pending` → `queued`(12), `stopped` → `stopped`(13).
- R9 (C2, D6·D10). 멈춘 행은 보존한다(스풀·사건·`run_id`). **기본 재실행**(`--retry-stopped` 없음)은 멈춘 행·끝난 행에 네트워크를 쓰지 않고 `stopped`로 남긴다. 다시 보내는 길은 114 조회 → 운영자가 **명시적으로** `--register --retry-stopped`로 같은 키를 재실행하는 것뿐이다(R15).
  115 CLI(`python -m setlister.tracking.outbox_requeue`)는 그대로 스풀 행을 `spool_present`로 거절한다. 새 모듈은 `finalize`·`stop`·`requeue`(099 메서드)·스풀 삭제·Run 상태 변경을 부르지 않고, 자동 requeue·자동 성공·앱 outbox 재시도가 없다.
- R10 (시각, 113 D6). Run `start_time_ms = created_ms`(원래), 종료 `end_time_ms = epoch_ms(updated_at)`, `registered_at = as_of =` 첫 등록 시각. 재실행도 첫 등록 시각을 쓴다(R7). `git_sha=unknown`, 결측은 113 그대로 `not_recorded_at_analysis_time`.
- R11 (원격 불가, D5). 첫 등록의 사전 검색이 전송 오류면 `tracking_unreachable`(14)이고 행을 쓰지 않는다. 이미 있는 행의 전송 실패는 099 재시도 일정(`queued`)이다.
- R12 (가림, NFR-10). 출력은 계약 3.4절 JSON 하나(정렬 키·ASCII)이고 `source_id`·경로·salt·URI·실험 이름·`last_error`·`artifact_uri`·예외 문구가 없다. outbox 바이트·MLflow 요청에 합성 `SECRET`·임시 경로가 없다. stderr 빔.
- R13 (의존 방향). `backfill_register.py`는 계약 1절 import만 쓴다. `api`·`ingest`·`db`·`tracking`·`segmentation`·`recognition`은 새 모듈을 import하지 않는다. `src/`에서 114 `outbox_inspect`·115 `outbox_requeue`를 import하는 곳은 `backfill_register.py`의 그 두 줄뿐이다(114·115 정적 검사가 정확히 그 둘만 허용, 계약 2.5절).
- R15 (소급 전용 명시 재시도, D10). `retry_stopped=True`(CLI `--retry-stopped`)일 때만, 그리고 아래가 **모두** 참일 때만 115 `requeue_one(backfill_path, key, now_ms=, spool_sha256=저장 스풀 해시)`로 그 키 행 하나를 `stopped → pending`으로 되돌린 뒤 R8의 업로더 단 `drain`으로 보낸다:
  소급 outbox에 그 키 행이 있고 `stopped`다 · 다시 만든 계획(`registered_ms = created_ms`)의 `add_terminal`이 `DUPLICATE`(원래 사실과 같음) · 계획 artifact가 `ready`이고 다시 인코딩한 스풀이 저장 스풀과 같은 버전·같은 본문 ·
  115 가드(행 `stopped`·이유 `permanent`/`attempts_exhausted`·식별 `resolved`/`unresolved`·저장값 형식) + 파일 이름 `backfill-outbox.db` + 파일 안 모든 행 `run_kind == backfill` + 그 키 스풀 `sha256 ==` 넘긴 해시가 백업 전·백업 검증·잠금 안 재확인에서 모두 참(계약 2.4절).
  하나라도 아니면 `requeue_refused`(15)이고 115가 이미 만든 백업 파일 말고는 아무것도 바뀌지 않으며 네트워크 0이다. 스풀은 지우거나 바꾸지 않고 그대로 업로더가 올린다. 성공한 재시도의 보고는 115 백업 파일 이름을 `requeue_backup`에 싣는다.
- R14 (099 키 필터, D9). `claim_next(owner, *, now_ms, analysis_key=None)`·`run_once(*, analysis_key=None)`·`drain(*, limit, analysis_key=None)`. `None`이면 지금 SQL·순서·임대·재시도 그대로(기존 099 테스트 무수정 통과). 키를 주면 선택 조건에 `analysis_key == 키` 하나만 더한다 — 기한·임대 만료·`pending` 조건, 백오프·멈춤·임대 갱신은 같다.

## 수용 기준

- AC-0 (R14 — T1). 기한 된 `pending` 행 둘(A가 더 이름) 중 `drain(limit=20, analysis_key=B)`는 B만 잡아 보내고 A의 행(상태·`attempts`·`next_attempt_ms`·임대·사건)과 A에 대한 MLflow 요청이 0이다. 키 없는 `drain`은 지금처럼 A부터 보낸다.
- AC-1 (R5, R6, R8, R10 — T2). S1을 처음 등록하면 `registered`·`enqueue=added`이고, 가짜 MLflow에 Run 하나가 `start_time == T0`·여는 태그 == `plan.opening.tags`(+ 키 태그)로 생기며, `log-batch`가 `plan.terminal.record`를 싣고 PUT 11개(`manifest.json` 마지막)의 바이트 == `plan.bundle`, `runs/update` 끝 시각 `T0+270000`·`FINISHED`, 소급 outbox 행 `finalized`·스풀 없음.
  보고의 시각 넷은 113 dry-run과 같은 값(`registered_at == as_of ==` 실행 시각, `analysis_created_at` 원래)이다.
  소급 outbox에 기한 된 다른 분석 행(먼저 `queued`로 남은 다른 키)이 있어도 S1 등록은 그 행을 건드리지 않는다(행 바이트·요청 0, D9).
- AC-2 (R7, R9, R10, R15 — T2). 같은 분석을 나중 시각에 다시 등록하면 `duplicate`·`registered`·같은 `run_id`·시각 넷 그대로이고 새 요청이 0이다. 첫 등록이 일시 오류로 `queued`였고 그 뒤 트랙이 바뀐 스냅샷으로 다시 등록하면 `conflict`이고 종료 사건 본문이 첫 계획 그대로이며 MLflow에 첫 기록이 올라간다.
  `permanent`로 멈춘 행은 `stopped`로 보고되고, 기본 재실행은 `stopped`·요청 0·스풀·사건 그대로·백업 파일 0이며, 115 기본 `requeue_one`은 그 행을 `spool_present`로 거절하고 파일 바이트가 같다(115 정책 유지).
  `retry_stopped=True` 재실행은 115 백업 하나(`tracking-outbox-requeue-<key>-<now_ms>.sqlite3`, 바꾸기 전 `stopped` 행·스풀 그대로)를 남기고 같은 `run_id`로 `registered`·PUT 11개(`store` 바이트 == 첫 `plan.bundle.files`)가 되며 보고 `requeue_backup ==` 그 이름이다.
- AC-2b (R15 — T2). `retry_stopped=True`가 아래에서 모두 `requeue_refused`이고 행·사건·스풀 바이트가 같고 요청 0: 행 없음(첫 등록) · `pending` 행 · `finalized` 행 · 트랙이 바뀐 스냅샷(`CONFLICT`) · 저장 스풀 본문 변조 · 멈춘 이유 `artifacts_corrupt`(115 `reason_not_allowed`).
  115 `requeue_one(..., spool_sha256=)` 직접 호출은 파일 이름이 `backfill-outbox.db`가 아니면 `path_refused`, 파일에 `run_kind != backfill` 행이 있거나 해시가 다르거나 스풀이 없으면 `spool_mismatch`이고 백업 파일·바이트 변화가 없다. `spool_sha256` 없는 기존 115 테스트는 통과한다 — 기본 경로는 115 함수 사이 호출 인자 형태까지 그대로이므로(계약 2.4절 호출 형태) `test_outbox_requeue_{apply,policy,backup}.py`·`outbox_requeue_fixtures.py`는 무수정, `test_outbox_requeue_{open,cli}.py`는 계약 2.5절 루프 한 곳만 고친다.
- AC-3 (R4, R5a, R6, R11 — T2). 앱 outbox에 같은 키 실시간 행이 있으면 `live_run_exists`·소급 outbox 파일 없음·요청 0. MLflow에 같은 키 Run이 있으면 `exists`·그 `run_id`·소급 outbox 행 없음·`runs/create`·`log-batch`·PUT 0. artifact `invalid_input`·스풀 인코딩 실패면 `artifacts_unavailable`·행 없음·요청 0.
  사전 검색 전송 오류면 `tracking_unreachable`·행 없음. 앱 outbox가 없음·DB 아님·소급 outbox와 같은 경로면 `outbox_unavailable`·파일 생기지 않음.
  `backfill-outbox.db`가 앱 outbox·원본 DB의 하드 링크이거나 심볼릭 링크(끊긴 링크 포함)면 `outbox_unavailable`이고 앱 outbox·원본 DB 바이트가 같으며 요청 0이다.
- AC-4 (R9, R12, R13 — T2). 보고 JSON 키 셋이 계약 3.4절과 같고 결정적이다. 보고·outbox 바이트·MLflow 요청 경로·본문에 `SECRET`·`SALT`·`PATH_TOKEN`·임시 경로·`"source_id"`가 없다. 새 모듈 import 집합 == 계약 1절(`ast`), `finalize`·`stop`·`requeue` 속성 호출 0, `requeue_one` 호출은 `retry_stopped` 조건 아래 하나뿐이고 `spool_sha256` 키워드가 있음, 역방향 import 0.
- AC-5 (R1, R2, R3, R12 — T3). CLI `--register`가 S1 파일 DB(`SPECIAL_NAME`)·앱 outbox·가짜 MLflow로 0과 `render_registration` 출력 하나를 내고, 앱 DB `fingerprint`·작업 폴더(`data/` 없음)가 그대로, stderr 빔, 실제 소켓 없음. 상태·거절이 계약 4절 종료 코드표대로다(`requeue_refused` 15). `--retry-stopped`가 있을 때만 `retry_stopped=True`가 넘어가고 기본은 `False`다.
  R1의 사용법 오류는 64이고 환경·DB를 건드리지 않는다. dry-run 출력은 113과 바이트 같고 HTTP 클라이언트를 만들지 않는다. 113 테스트는 import 집합 한 곳 말고 무수정 통과한다.

## 결정 (2026-12-24 총괄 확정)

| ID | 질문 | 확정 | 대안(채택 안 함) | 영향 |
|---|---|---|---|---|
| D1 | 소급 행을 어느 outbox에 넣고 누가 보내나 | **앱 outbox 옆 전용 `backfill-outbox.db`, CLI가 업로더 단 099 송신기로 직접 비움.** 앱 송신기는 이 파일을 모른다 | (a) 앱 outbox + 앱 송신기 — 업로더 없는 앱이 스풀 없이 `finalize`(관찰 1, C2 위반) · (b) 앱 outbox + CLI가 비움 — 앱 송신기와 경합, 같은 위험 · (c) `tracking/*`에 "업로더 필수" 행 표시 — 099 스키마 변경, 범위 밖 | T2 |
| D2 | 실시간 기록과의 충돌 | **로컬: 앱 outbox에 같은 키 행 → `live_run_exists`. 원격: 첫 등록 전 `find_runs`에 Run → `exists`(089 7절), 쓰지 않음** | 송신기 검색 후 생성에 맡김 — 실시간 Run에 붙음(관찰 2) · 원격 Run의 `run_kind` 태그 확인 — `rest.py` 변경 | T2 |
| D3 | 재실행의 등록 시각 | **소급 outbox 행의 `created_ms`(첫 등록 시각)를 다시 씀** → 같은 사실 `duplicate`, 트랙 변경 `conflict`(첫 기록 유지, 113 FB-3) | 매 실행 시각 — 늘 `conflict`(관찰 3) · 재실행 거절 — 일시 오류 뒤 이어 보낼 길이 없음 | T2 |
| D4 | artifact가 준비되지 않은 첫 등록 | **쓰기 전 거절 `artifacts_unavailable`(9).** 소급은 언제든 다시 만들 수 있으므로 멈출 행을 만들지 않음 | 116 D2처럼 스풀 없는 종료 기록 — 업로더 아래 `artifacts_absent`로 영구 멈춤(115 대상 아님) | T2 |
| D5 | 사전 검색이 안 될 때 | **`tracking_unreachable`(14), 행 없음** — 확인 못 한 채 쓰면 나중에 송신기가 남의 Run에 붙을 수 있음 | 쓰고 `queued` — D2 보호가 빠짐 | T2 |
| D6 | C2 적용 | **보존·수동 재시도만**: 멈춘 행은 `stopped`(13) 보고, 기본 재실행은 네트워크 0, 운영자가 명시한 `--retry-stopped` 재실행만 115 검사를 거쳐 되살려 이어 보냄(D10). 폐기·끝내기·Run 상태 변경·자동 requeue 없음. **경로 분리**: 쓰기로 열기 전에 소급 outbox가 앱 outbox·원본 DB와 같은 파일(같은 경로·심볼릭 링크·하드 링크)이면 거절(R5a) | — (사용자 결정) | T2 |
| D7 | CLI 표면 | **같은 CLI `python -m setlister.pipeline.backfill`에 `--register` + `--outbox PATH`(앱 outbox, 필수, 파일 경로만 — 113 D3).** 둘 다 없으면 113대로 10 | 별도 모듈 CLI — 089 7절·113 FB-1의 "같은 CLI 플래그"와 다름 · 환경 변수로 outbox 경로 — 113 D3과 어긋남 | T3 |
| D8 | 종료 코드 | `registered`·`exists` 0, `artifacts_unavailable` 9, `live_run_exists` 11, `queued` 12, `stopped` 13, `tracking_unreachable` 14, `requeue_refused` 15(D10), `outbox_unavailable` 6(앱 DB와 같은 "열 수 없음", C2 경로 분리 거절 포함). 113 코드 그대로 | 상태를 모두 0 — 자동화가 미완료를 못 봄 | T3 |
| D10 | 소급 멈춘 행(스풀 있음)의 수동 재시도 — 115 D8 `spool_present`와 AC-2 충돌(T2 STOPPED) | **소급 전용 명시 재시도.** `register_backfill(..., retry_stopped=True)`(CLI `--retry-stopped`, 기본 꺼짐)만 115 `requeue_one`에 선택 키워드 `spool_sha256`을 넘긴다. 115는 그 키워드가 있을 때만 스풀을 허용하되 파일 이름 `backfill-outbox.db`·파일 안 모든 행 `run_kind=backfill`·그 키 스풀 해시 일치를 백업 전·백업 검증·잠금 안에서 확인한다(아니면 `path_refused`/`spool_mismatch`). 119는 그 전에 `DUPLICATE`(원래 사실)·다시 인코딩한 스풀 == 저장 스풀을 확인한다. 되살린 뒤 같은 실행이 업로더 단 `drain(analysis_key=key)`로 보낸다. 115 CLI·기본 가드·`requeue_one` 기본 호출·종료 코드 기존 값 무변경 | (a) 115 `spool_present` 해제(전역) — 업로더 없는 앱 송신기가 스풀을 지움(115 D8 이유 그대로) · (b) 스풀 삭제 뒤 requeue — artifact 없이 끝남(C2 위반) · (c) `backfill_register`가 115 백업·가드를 복사 — 검증 중복, 115 백업 검증이 스풀을 거절 · (d) AC-2 기대를 `stopped` 영구로 낮춤 — C2 "관리자 수동 재시도" 길이 없음 · (e) 자동 requeue — C2 위반 | T2·T3 |
| D9 | 한 실행이 보내는 범위 | **지정한 분석 키 하나만.** 099 `claim_next`·`run_once`·`drain`에 선택 키워드 `analysis_key` 하나를 더해 `drain(limit=20, analysis_key=key)`. 기본(`None`) 경로·재시도·임대 의미 무변경. 소급 outbox 전용 DB 유지 | `drain(limit=20)` 키 무관 — 앞서 `queued`로 남은 다른 분석 행을 보냄(관찰 9), 분석 하나만 등록하라는 승인(Dev 분석 1)과 어긋남 · 소급 outbox를 분석마다 따로 — 파일이 늘고 114·115 조회가 복잡해짐 | T1·T2 |

## 범위 밖

| ID | 내용 | 막는 것 |
|---|---|---|
| FB-6·Dev 분석 1 | Dev 컨테이너에서 실제 분석 ID 1 dry-run·`--register` 대조, 실제 MLflow | **총괄 관문(G-Z6·106 C4)** — 작업자는 Dev에 접근하지 않음 |
| 여러 분석 일괄 등록 | `--source-id` 여러 개·범위 | 요청 없음(새 선택 범위 금지) |
| 원격 Run `run_kind` 확인 | `find_runs`가 태그를 돌려주게 | `tracking/rest.py` 배정 |
| 112 F4 열린 실시간 Run 닫기 | 116 D4 | 112 F4 |
| FB-5 102 v2 | stub 여부 `None`·등록 CLI git sha 태그 | 총괄 |
| 089 7절·3절 문서 정리 | 모듈 위치(113 C1)·`--database` 형식(C2)·`--outbox` 추가 | 총괄(공유 문서) |

## 결정 기록

- 2026-12-24 설계(Claude): 등록은 새 모듈 `backfill_register.py` 하나에 모은다(입출력 CLI `backfill.py`는 분기·종료 코드만). 새 pydantic 모델은 `RegisterReport` 하나, 새 Protocol·추상 없음.
- 2026-12-24 설계: 기록기(`OutboxRecorder`)는 쓰지 않는다 — 여는 사건을 다시 만들고 실패를 삼켜 거절 이유를 잃는다(관찰 4). `TrackingOutbox.add_terminal`을 직접 부른다.
- 2026-12-24 설계: 113 `BackfillRefusal`에 이유 넷을 더한다(`render_refusal` 하나로 거절 출력 통일). 113 `render_refusal` 매개변수 테스트는 `list(BackfillRefusal)`이라 새 이유도 덮는다.
- 2026-12-24 총괄 확정: D1~D8은 `864a86f` 권고 그대로 확정. C2에 경로 분리를 더한다 — 쓰기로 열기 전에 소급 outbox가 앱 outbox·원본 DB의 별칭(같은 경로·심볼릭 링크·하드 링크)이면 거절(R5a, 계약 2.3절 1).
- 2026-12-24 총괄 확정 D9: 등록은 지정한 분석만 보낸다. 키 무관 `drain(limit=20)`은 앞서 남은 다른 소급 행을 보낼 수 있어 "Dev 분석 1만" 승인과 어긋난다(관찰 9). 전용 소급 DB는 유지하고, 099 선택·송신 경로에 좁은 선택 키워드 `analysis_key`를 더한다(기본 경로·재시도·임대 의미 무변경, R14). 그 밖의 선택 기능은 더하지 않는다.

- 2026-12-24 설계(Claude, D10): T2 구현이 AC-2에서 115 D8 `spool_present`(`outbox_requeue.py:180-181`)와 부딪혀 STOPPED(`.agent-reports/119-T2.md`). 사용자 C2(보존·관리자 명시 재시도만)를 지키며 115 기본 동작을 그대로 두는 가장 좁은 길로 소급 전용 명시 재시도를 정했다(R15, 계약 2.4절). 115 D8은 G-Z5·C2가 닫혀 있는 동안의 거절이었고 C2가 결정된 지금도 앱 outbox(업로더 없을 수 있음)에는 그대로 유지한다 — 스풀 허용은 업로더 단 CLI만 비우는 전용 소급 outbox에서, 원래 사실·원래 스풀과 해시가 맞는 지정 키 하나에만 적용한다. 115 문서는 이 스펙 단계에서 고치지 않았다(115 확장은 이 계약 2.4절이 기준, 총괄이 115 문서 정리).
- 2026-12-24 코디네이터 결정(D10 호환, Claude 문서 반영): T2 D10 재시작이 GREEN 34 뒤 보존 회귀 11건으로 STOPPED(`.agent-reports/119-T2.md`, `119-T2-d10.patch`). ① 115 `after_backup` 래퍼(`outbox_requeue_fixtures.py:171`)가 `now_ms`만 받아 기본 경로의 `spool_sha256=None` 전달이 9건 `TypeError` → 도우미는 고치지 않고 기본 경로가 115 호출 형태를 그대로 쓴다(`None`이면 키워드 생략, 해시는 소급 명시 재시도에서만, 계약 2.4절). ② 114·115 import 방향 테스트 네 곳이 `src/` 전역에서 두 모듈 import를 금지해 계약 1절 필수 import와 충돌 → 파일 건너뛰기·단언 삭제 없이 `backfill_register.py`의 정확한 두 `from` 줄만 허용하고 정확히 한 번씩을 요구한다(계약 2.5절). 제품 범위·C2·115 CLI·기본 가드 무변경. T3 정적 import는 추가 허용이 필요 없음을 확인했다. 보존 회귀 목록에 114 네 파일을 더했다.

## 미결 사항

없음. Q1(D1~D9 확정)은 2026-12-24 총괄이 닫았다(아래 결정 기록).

## 검증 기록

**2026-12-24 spec-verify 통과(범위 한정, tasks.md "검증" 절).** 범위 `c951896..32dff05`(구현 `369645a`·`eee8831`·`3a2860a`), 백엔드만(UI 없음 — 화면 확인·E2E·프론트엔드 해당 없음).

- **백엔드 VERIFY 한 번**(`.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·sync·네트워크 없음, HEAD `32dff05`): `ruff check .` All checks passed · `ruff format --check .` 868 files already formatted · `mypy` 120 source files no issues · `pytest -q --junitxml` **2815 passed, 5 skipped, 13 deselected**(388초), 커버리지 **100%**(TOTAL 8568문·1918분기, 누락 0). 119 파일: `backfill.py` 112·14, `backfill_plan.py` 83·8, `backfill_register.py` 114·20, `outbox.py` 377·88, `outbox_requeue.py` 248·64, `sender.py` 146·34 — 모두 100%. 원문 로그 `.agent-reports/119-verify-{ruff-check,ruff-format,mypy,pytest}.log`·`119-verify-junit.xml`. 수치가 T3 Codex 원문 로그 `119-T3-pytest--q.log`(2815 passed·5 skipped·13 deselected·100%)와 같다. 경고 8건은 기존 의존성(starlette·authlib deprecation)·`test_chroma.py` librosa 경고로 119와 무관.
- **skip 5건(Windows 권한, 따로 표기)**: 119 `test_backfill_outbox_aliases_are_refused_before_writing[sym-live|sym-source|sym-missing]` 3건("symlink privilege unavailable") — 같은 `if` 줄은 하드 링크·원본 자체 경우 3건(통과)이 덮고 커버리지 100%이지만, **심볼릭 링크 동작은 이 환경에서 실행 확인되지 않음**(POSIX·Dev에서 확인 권장). 그 밖 2건은 119 밖 기존 skip: 115 `test_backup_is_owner_only_on_posix`(POSIX 권한), 115 `test_aliased_outboxes_are_refused[symbolic]`.
- **범위**: `git diff c951896..HEAD` 18파일 = `specs/119-*` 셋 + 세 태스크 `수정 파일` 합집합. `tracking/*`는 `outbox.py`·`sender.py`(T1 선택 키워드)·`outbox_requeue.py`(T2 2.4절)만. `ingest`·`api`·`db`·`segmentation`·`recognition`·`analysis_snapshot.py`·`live_facts.py`·`live_tracking.py`·`scripts`·`deploy`·`docs/`·`specs/README.md`·`pyproject.toml`·`uv.lock`·`tests/test_architecture.py`·`tests/conftest.py` `git diff --quiet` 통과. 구현 커밋 트레일러 `Task: 119-T1/T2/T3`.

| AC | 테스트(junit 실행 목록에서 이름 확인) | 결과 |
|---|---|---|
| AC-0 | `test_tracking_sender.py::test_drain_for_one_key_leaves_other_due_rows` | 1 passed |
| AC-1 | `test_backfill_register.py::test_register_uploads_the_backfill_run_once`, `::test_register_sends_only_the_named_analysis` | 1·1 passed |
| AC-2 | `::test_second_registration_is_a_duplicate_without_network`, `::test_changed_facts_keep_the_first_record`, `::test_stopped_rows_are_kept_until_an_explicit_retry` | 1·1·1 passed |
| AC-2b | `::test_retry_stopped_refuses_unless_the_original_stopped_row_matches`(6), `::test_backfill_spool_requeue_is_narrow`(4) | 6·4 passed |
| AC-3 | `::test_live_row_refuses_without_writing`, `::test_existing_remote_run_is_reported_not_joined`, `::test_unready_artifacts_are_refused_before_writing`(2), `::test_unreachable_tracking_writes_nothing`, `::test_unusable_outbox_paths_are_refused`(8), `::test_backfill_outbox_aliases_are_refused_before_writing`(6) | 모두 passed, 단 별칭 6건 중 심볼릭 3건 skip(위) |
| AC-4 | `::test_registration_report_carries_no_private_values`, `::test_refusal_reasons_render_like_113`, `::test_register_module_imports_and_dependency_direction`, 2.5절 네 노드(`test_outbox_inspect_open`·`test_outbox_inspect_cli`·`test_outbox_requeue_open`·`test_outbox_requeue_cli`의 import 방향 테스트) | 모두 passed |
| AC-5 | `test_backfill_register_cli.py`의 여섯(`exit_codes` 10, `usage_errors` 8 매개변수 포함), `test_backfill_cli.py::test_cli_module_imports_and_dependency_direction` | 모두 passed |

세 태스크 `테스트:` 노드 29개(중복 포함) 모두 junit에 있음, 실패·누락 0.

- **계약 대조(문자 그대로)**: 1절 — `backfill_register.py` import 집합이 1절 목록과 같고 114·115 두 `from` 줄 이름 2·3개; `requeue_one` 호출은 `_retry_stopped` 안 1건(`spool_sha256=stored_spool.sha256`), `_retry_stopped` 호출은 `if retry_stopped:` 안 1건; 금지 속성 호출 없음. 2.0절 — 시그니처 셋과 `analysis_key is not None`일 때만 `.where(...)` 하나, 기본 SQL·정렬·임대 무변경. 2.3절 1~9(5a·7a 포함) — 경로·별칭 검사(한 `try`·한 `if`)가 `make_outbox_engine`보다 먼저, 실시간 행 114 읽기 전용, `registered_ms = stored.created_ms`, 5a 전제가 6·7 전, 6.1~6.4·7·7a 1~3·8(`drain(limit=REGISTER_DRAIN_LIMIT, analysis_key=...)`, 업로더 단 송신기)·9 상태 표 순서 그대로. 2.4절 — 호출 다섯 곳이 `None`이면 115 인자 글자 그대로인 조건식, `SPOOL_PRESENT` 자리에서만 `SPOOL_MISMATCH` 분기, `PATH_REFUSED`는 `check_outbox_path` 바로 뒤, `EXIT_CODES`에 16 덧붙임만. 3.1절 보고 키 집합 그대로. 4절 — import 여섯 이름, `transport` 키워드, 인자 셋, 사용법 검사, `EXIT_CODES`(6·9·11·14·15)·`REGISTER_EXIT_CODES`(0·0·12·13) 표 그대로. CONTRIBUTING 3.1 — diff에 `Any`·`# type: ignore`·새 `pragma: no cover`·`model_construct` 없음, 컬렉션 타입은 모두 매개변수화.
- **D1~D10 대조**: D1 전용 `backfill-outbox.db`·업로더 단 송신기 직접 비움 · D2 앱 outbox 같은 키 → `live_run_exists`, 첫 등록 전 `find_runs` → `exists` · D3 `created_ms` 재사용 → `duplicate`/`conflict` · D4 쓰기 전 `artifacts_unavailable` · D5 전송 오류 → `tracking_unreachable`·행 없음 · D6 폐기·끝내기·자동 requeue 없음, 기본 재실행 `stopped` 보존 · D7 같은 CLI `--register --outbox` · D8 종료 코드표 · D9 키 하나만 `drain` · D10 `--retry-stopped`만 115 해시 조건 경유 — 모두 코드와 일치, 각 결정의 테스트 통과.
- **하지 않은 것**: Dev·실제 MLflow·실제 DB·분석 ID 1 대조(G-Z6·106 C4), E2E·프론트엔드, 설치·네트워크, 무관한 탐침 재실행. 공용 문서(`specs/README.md` 현황·"다음 차례")는 이번 작업 지시(공용 문서 수정 금지)에 따라 **갱신하지 않음** — 코디네이터가 반영.
