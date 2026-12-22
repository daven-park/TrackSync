# 102 태스크

이 스펙의 태스크는 T1~T7이다. 새 모듈 `src/setlister/tracking/payload.py`, 테스트 도우미 `tests/tracking_payload_fixtures.py`, 새 테스트 2개만 바꾼다.
순수 함수와 합성 사실(contract 9절)만으로 검증하고, T7만 임시 디렉터리의 실제 outbox 파일을 쓴다. 파이프라인 연결·계측·artifact·D/E 모듈 대조는 spec.md "후속 연동"이다.

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~9절에서 **그대로 복사**한다. 10절은 범위가 아니다.
- 기준: `71dfd1c`(101 Done). 099 `outbox.py`의 공개 이름(`Outcome`·`RunKind`·`RunRecord`·`RecordMetric`, T7은 `TrackingOutbox`·`RunOpening`·`TerminalEvent`·`EnqueueResult`·`make_outbox_engine`·`ensure_outbox_schema`·`FORBIDDEN_KEY_TOKENS`)와
  094 `batch.split_batch`·`Metric`(테스트만)을 import만 한다. 089·094·099·101 모듈과 그 테스트, `tests/test_architecture.py`, `tests/conftest.py`는 **수정 파일이 아니다**. 바꿔야 할 것 같으면 멈추고 보고한다.
- `payload.py`는 `setlister.db`·`ingest`·`segmentation`·`recognition`·`api`·`tracklist`와 같은 패키지의 `rest`·`sender`·`lifecycle`·`recorder`·`batch`를 import하지 않는다(T1 테스트가 `ast`로 확인).
  D의 `setlister.segmentation.coverage`와 E의 `setlister.recognition`은 이 브랜치에 **없다**. 만들거나 흉내 내지 않는다. 테스트는 `setlister.db.models`를 import해도 된다(라벨 대조).
- 백엔드 VERIFY: `PYTHONUTF8=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. e2e·고정 포트·네트워크·실제 MLflow·`data/`·`.env`를 쓰지 않는다.
- `tests/test_tracking_payload.py` 맨 위 `pytestmark = pytest.mark.unit`, `tests/test_tracking_payload_outbox.py`는 `pytest.mark.integration`(파일 기반 SQLite — CONTRIBUTING 5.2).
  테스트 파일 사이 import 금지. 공통 사실은 `tests/tracking_payload_fixtures.py`에서만 가져온다(096 `tests/segment_audit_fixture.py`와 같은 도우미 방식).
- 부동소수 비교는 `pytest.approx(abs=1e-9)`. 사실 변형은 `model_copy(update=...)`로 만든다(원본 공유 금지 — frozen).
- `Any`·맨 컬렉션·`# type: ignore` 금지. 결측·값 단언은 단위 이름(`missing.<단위>`)과 키로 하고, 문구·문자열은 계약에서 복사한다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |

## 태스크

### T1 개인정보 필드가 없는 사실 모델과 합성 고정 입력을 만든다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_tracking_payload.py::test_facts_reject_private_fields, tests/test_tracking_payload.py::test_facts_reject_free_text_outside_formats, tests/test_tracking_payload.py::test_facts_reject_structural_violations, tests/test_tracking_payload.py::test_fixture_facts_are_valid, tests/test_tracking_payload.py::test_payload_module_imports_only_allowed_modules
- 수정 파일: src/setlister/tracking/payload.py, tests/tracking_payload_fixtures.py, tests/test_tracking_payload.py
- 메모:
  - contract 3절의 형식(`ModelId`·`Hex64`·`GitSha`·`ExceptionName`), 수 타입(`bool` 거절), 모델 전부, `RUNTIME_STATUSES`, 구조 검사 문구 8개. 2절 상수 중 `SEGMENT_LABELS`만 만든다(나머지 2절·4절 이후 이름은 T2부터).
  - 도우미: `T0`, `f1_measurement()`, `live_full_facts()`, `upload_failed_facts()`, `backfill_facts()` — contract 9절 표 그대로. 매번 새 객체를 돌려준다.
  - `test_facts_reject_private_fields`(parametrize): `AnalysisFacts`·`RunContext`·`TrackFacts`·`RecognitionFacts`에 `title`, `source_url`, `channel_name`, `thumbnail_url`, `email`, `note`, `artist`, `user_id`, `source_id` 키를 더해 `model_validate` → `ValidationError`.
  - `test_facts_reject_free_text_outside_formats`(parametrize): 모델 ID `a@b.co`, `https://x@y`, `Panns@1`, `panns@ 1`, 33자 이름, 체크포인트 대문자 hex·63자, Git SHA `0123ABC`·6자, 실패 이름 `bad name`·`https://x`, `True`를 int 자리(`chunks.total`)·float 자리(`duration_seconds` 제외 아무 float)에, `nan`·`inf`·음수를 float 자리에, `UnitFloat`에 1.01 → 모두 `ValidationError`.
    `duration_seconds`는 `None`·`-1.0`·`nan`을 **받는다**(결측 판정은 빌더).
  - `test_facts_reject_structural_violations`(parametrize): 구조 검사 표 8행 각각 → `ValidationError`이고 메시지에 계약 문구가 들어 있다. 경계: 모델 4개는 통과, 5개·중복은 거절. backfill 사실에 `stages.extract_started_ms` 하나만 넣어도 거절.
  - `test_fixture_facts_are_valid`: 세 도우미가 예외 없이 만들어지고 `live_full_facts() == live_full_facts()`, 서로 다른 객체.
  - `test_payload_module_imports_only_allowed_modules`: `ast`로 `payload.py`의 import를 읽어 `setlister.`로 시작하는 이름이 `setlister.tracking.outbox`(와 그 공개 이름)뿐임을 확인한다.
- 커밋: feat(tracking): define privacy-safe analysis facts for the run payload
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`56f73f0`. Claude 독립 검토 통과(조건 1개): `tests/test_tracking_payload.py` 78 passed, `payload.py` 라인·브랜치 100%(162문·20분기), 세 파일 ruff·format·mypy 통과, 변경 파일 3개(태스크 표와 같음), 트레일러 `Task: 102-T1`·`Co-Authored-By: Codex`, agent_scope `dd9440a..56f73f0` rc=0. RED는 모듈 없음으로 수집 실패, 전체 VERIFY 1523 passed·100%는 Codex 보고(`.agent-reports/102-T1-verify.txt`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 3절 형식 4개 정규식·`bool` 거절(StrictInt·StrictFloat)·`UnitFloat`·`TopK` 1~5·`chunk_workers >= 1`·`chunk_seconds > 0`·`*_ms >= 0`, 모든 모델 frozen·extra 금지, `RUNTIME_STATUSES`와 `RuntimeFacts.status` Literal 8개가 같음, 구조 검사 8문구 그대로·값 원문 없음, `SEGMENT_LABELS`만 2절에서 만듦.
    테스트: 개인정보 키 9개 × 모델 4개 `extra_forbidden`, 자유 문자열·수 위반(메모 목록 + 체크포인트 251자·`chunk_seconds 0`·`workers 0`·`top_k 6` 추가), 구조 8행(backfill은 7 하위 경우, `extract_started_ms` 하나만으로 거절), 모델 4개 통과·5개·중복 거절, `duration_seconds`는 `None`·`-1.0`·`nan` 수용.
    고정 입력 3개가 9절 표와 같고 매번 새 객체(LIVE_FULL post·pre도 별개). `ast` 검사로 `setlister.*` import는 `setlister.tracking.outbox`의 `Outcome`·`RunKind`뿐.
  - **고칠 점(T2에서 함께)**: `CoverageFacts.duration_seconds`가 `StrictFloat | None`이라 `nan`·`inf`·`-1.0`을 받는다. 3절 "별도 표시가 없으면 float는 유한하고 `>= 0`"과 결정 기록(유한·음수 위반은 `ValidationError`)에 따라 예외는 `AnalysisFacts.duration_seconds`와 `LoudnessFacts.delta`뿐이므로 `NonNegativeFloat | None`으로 바꾸고 `test_facts_reject_free_text_outside_formats`에 `segments.post_merge.coverage.duration_seconds`의 `nan`·`-1.0` 경우를 더한다.
  - 사소한 점(수용): 고정 입력의 humming `p5/p50/p95=1`, talk `p50_seconds=2`가 int 리터럴이다(9절은 1.0·2.0, 값·동등성 같음). 테스트가 `duration_seconds=True`도 넣는데 메모 범위 밖이지만 거절이 맞다. 앞선 중단 시도(`102-T1-prior-STOPPED.md`)가 1절에서 열지 않기로 한 `db/models.py`를 조회했다 — 변경 없음, 기록만 남긴다.

### T2 기록 단위·허용 목록과 파라미터·태그를 만든다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_tracking_payload.py::test_record_units_match_the_contract, tests/test_tracking_payload.py::test_opening_tags_match_the_contract, tests/test_tracking_payload.py::test_params_follow_run_kind_and_recognition_mode, tests/test_tracking_payload.py::test_fixed_terminal_tags
- 수정 파일: src/setlister/tracking/payload.py, tests/test_tracking_payload.py
- 메모:
  - contract 2절 전부(`MissingReason`, `UnitKind`, `RecordUnit`, `RECORD_UNITS` 49개 표 순서, `PARAM_KEYS`·`OPENING_TAG_KEYS`·`TERMINAL_TAG_KEYS`·`METRIC_KEYS`), 4절(`build_opening_tags`, `iso_ms`, 종료 고정 태그, 파라미터 표), 8절 `RunPayload`와 `build_run_payload`의 뼈대.
    이 태스크의 `build_run_payload`는 파라미터·종료 고정 태그·파라미터 단위의 결측 태그만 채우고 `metrics=[]`다(T3~T5가 채운다). `check_allowlist`는 T6이다.
    `tracksync.missing_count`는 지금까지 만든 결측 태그 수다(T6이 전체를 고정).
  - 결측 결정 순서(2절 1~7)는 한 곳(단위 이름 → 이유를 고르는 함수)에 둔다. 이후 태스크가 같은 함수에 단위를 더한다.
  - `test_record_units_match_the_contract`: 단위 49개·이름 순서·종류, 키 수 15/7/58/127, 모든 키가 099 키 정규식 `^[a-z0-9][a-z0-9_.\-/]{0,249}$`에 맞고 `[._\-/]` 토큰이 `FORBIDDEN_KEY_TOKENS`와 겹치지 않으며 `user_id`·`source_id`를 포함하지 않음, 단위끼리 키가 겹치지 않음.
  - `test_opening_tags_match_the_contract`: LIVE_FULL → 7개 키·값 문자열 그대로(`tracksync.analysis_created_at=2026-01-01T00:00:00.000+00:00`, `registered_at=2026-01-01T00:01:00.000+00:00`), UPLOAD_FAILED → `git_sha=unknown`, `platform=upload`, platform None → `unknown`. 099 예약 키 3개가 없다.
  - `test_params_follow_run_kind_and_recognition_mode`: LIVE_FULL 15개 값(`classifier.model=panns@1`, `threshold.singing=0.05`, `smooth_seconds=1.0`, `chunk_workers=2`, `device=cpu`, `recognition.mode=suggest`, `recognition.model=clews_raw@045`, `recognition.top_k=3`, `catalog="cd"*32`),
    모델 2개 `("panns@1", "heuristic@0")` → `heuristic@0+panns@1`, UPLOAD_FAILED → `missing.classifier.model=no_values`·인식 4개 `not_measured`, BACKFILL → 2~15번 `not_recorded_at_analysis_time`,
    LIVE_FULL의 인식을 off로 바꾸면 `recognition.mode=off`와 `recognition.model`·`recognition.top_k`·`catalog`=`not_applicable`, suggest인데 catalog None → `catalog=not_measured`. 파라미터 키와 같은 단위의 결측 태그가 동시에 있지 않다.
  - `test_fixed_terminal_tags`: 세 고정 입력에서 7개 고정 태그 값(`terminal_at_source` live `commit`·backfill `sources.updated_at`, BACKFILL `tracks.as_of=2026-01-31T00:00:00.000+00:00`, `eval.status`·`eval.reason`, `segment_coverage.schema=1`), `RunPayload.outcome`·`end_time_ms`가 사실과 같다.
- 커밋: feat(tracking): build the v1 run params and tags from an allowlist
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`fcf3e27`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_payload.py` 85 passed(T1 78 + 보정 3 + T2 4), `payload.py` 라인·브랜치 100%(235문·32분기), 두 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 102-T2`·`Co-Authored-By: Codex`, agent_scope `292d36b..fcf3e27` rc=0. RED(보정 nan·inf·-1.0 DID NOT RAISE, T2 4건 AttributeError)와 전체 VERIFY 1530 passed·100%는 Codex 보고(`.agent-reports/102-T2.md`·`102-T2-verify.txt`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - T1 조건 해소: `CoverageFacts.duration_seconds`가 `NonNegativeFloat | None`(ge=0, allow_inf_nan=False)이고 `segments.post_merge.coverage.duration_seconds`의 `nan`·`inf`·`-1.0` 거절 경우가 더해졌다. 예외 두 곳(`AnalysisFacts.duration_seconds` `StrictFloat | None`, `LoudnessFacts.delta` 음수 허용)은 바뀌지 않았고 고정 입력의 커버리지 D(25.4·25.4·None)는 그대로 통과한다.
  - 검토 확인: 2절 상수·`MissingReason` 10개·`UnitKind`·`RecordUnit`(frozen·extra 금지)이 계약과 같다. `RECORD_UNITS` 49개 이름·순서·종류(15/1/33)와 모든 키 철자를 표와 하나씩 대조했다(seg.range 25·seg.count 5·seg.len 3×4·pre_ 35, 지표 127). 키 수 15/7/58/127. 시작 태그 7개·`iso_ms`(timedelta)·예약 키 없음, 종료 고정 태그 7개(live `commit`·backfill `sources.updated_at`), 파라미터 형식(float `repr(float)`, int `str`), `params`·`tags`·`missing` 키 오름차순, `metrics=[]`(T3~T5), `check_allowlist` 없음(T6), `recognition.runtime` 태그 없음(T5).
    결측 결정은 `_missing_reason` 한 곳이고 순서가 2절(2 not_applicable → 3 소급 → 6 None → 7 `no_values`)과 같다. 추가 탐침: 소급 + 인식 off → model·top_k·catalog `not_applicable`, mode `not_recorded_at_analysis_time`(2가 3보다 먼저), 실시간 `models=()` → `no_values`·`missing_count=1`, 실시간 인식 None → 4개 `not_measured`.
  - 사소한 점(수용): `test_record_units_match_the_contract`는 단위별 키 철자를 16번 외에는 직접 단언하지 않는다(수·정규식·중복만) — 철자는 이 검토에서 대조했고 T3~T6 값 단언이 다시 고정한다. `test_fixed_terminal_tags`의 `missing_count`는 같은 결과의 태그에서 세므로 순환적이다 — T6이 수를 고정한다. `_missing_reason`이 값 인자를 받는 모양은 T3 이후 단위를 더할 때 사실 기반 분기와 함께 정리해도 된다.

### T3 시간·청크·트랙·점수·자원 지표를 측정 경계대로 만든다
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_tracking_payload.py::test_time_metrics_follow_stage_boundaries, tests/test_tracking_payload.py::test_time_metrics_reject_out_of_order_stages, tests/test_tracking_payload.py::test_count_and_score_metrics, tests/test_tracking_payload.py::test_resource_loudness_and_retry_missing_reasons
- 수정 파일: src/setlister/tracking/payload.py, tests/test_tracking_payload.py
- 메모:
  - contract 5절 단위 17~33. 백분위수는 5절 끝 규칙(선형 보간, n=1이면 그 값).
  - `test_time_metrics_follow_stage_boundaries`: LIVE_FULL 7개 값(60·100·40·60·10·210, `speed_x = 25.4/210`), UPLOAD_FAILED(download `not_applicable`, extract 60, segmenting·finalize `not_reached`, queue 30, wall 60, speed `duration_missing`, media `duration_missing`),
    BACKFILL 18~24 `not_recorded_at_analysis_time`·media 25.4. LIVE_FULL에서 단계 시작을 모두 지우면 18~24 `not_measured`. YouTube인데 download만 있고 terminal이 그 시각과 같으면 wall 0 → `speed_x=empty_denominator`, download 0.0.
  - `test_time_metrics_reject_out_of_order_stages`(parametrize): 빈 단계 뒤 값(segmenting 없이 finalize), 시각 감소, `created_ms` > 첫 시작, 마지막 시작 > terminal → 18~24 모두 `inconsistent`, `media.duration_seconds`는 그대로 값.
  - `test_count_and_score_metrics`: LIVE_FULL `chunks.total 2.0`·`other 0.0`, wall p50 16.0·p95 19.6·max 20.0, `recovery.restarts 0.0`, tracks 4개, `score.singing.*`(count 2, null 0, min 0.42, p50 0.66, mean 0.66, max 0.9).
    BACKFILL `chunks.other 0.0`·`failed 1.0`, score count 2·null 1·통계 모두 0.42. UPLOAD_FAILED `chunks.wall=no_values`·`score.singing.stats=no_values`. LIVE_FULL 점수 3개로 바꾸면(`tracks.candidates` 2) `score.singing.stats=inconsistent`이고 `score.singing.counts`는 값.
  - `test_resource_loudness_and_retry_missing_reasons`: LIVE_FULL resource 3.5·512.0, 실시간 `resource_supported=False`면 값이 있어도 `unavailable_on_platform`, supported True·None → `not_measured`, BACKFILL `not_recorded_at_analysis_time`.
    `loudness.values` 26.0, None → `no_values`. `chunks.retries`는 LIVE_FULL `not_measured`, BACKFILL `not_recorded_at_analysis_time`이고 지표 키가 어디에도 없다.
- 커밋: feat(tracking): record stage times, chunk counts and singing scores with explicit gaps
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`2155d56`. Claude 독립 검토 통과(조건 1개): `tests/test_tracking_payload.py` 92 passed(T2까지 85 + T3 7), `payload.py` 라인·브랜치 100%(322문·70분기), 두 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 102-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range bcf622e..2155d56` rc=0. RED(지표 빈 목록으로 7건 실패)와 전체 VERIFY 1537 passed·100%는 Codex 보고(`.agent-reports/102-T3.md`·`102-T3-verify.txt`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 측정 경계가 5절과 같다 — 적용 단계 YouTube 4개·업로드 3개, 단계 끝 = 다음 시작, 마지막 끝 = `terminal_ms`, queue `(첫 시작 − created)/1000`, wall `(terminal − 첫 시작)/1000`, speed `D / wall`. 시간 검사 4종(앞쪽 연속 구간 아님·감소·`created > 첫 시작`·`마지막 시작 > terminal`)은 `pairwise([created, *starts, end])`의 엄격한 `>`라 같은 시각은 통과(탐침: 모든 시각이 같거나 created·terminal과 같아도 값 0.0). YouTube인데 download 없이 extract만 있으면 `inconsistent`. 시작 없음 → `not_measured`, wall 0 → `empty_denominator`, D `None`·0·음수·`nan`·`inf` → `duration_missing`.
    청크 `other = total − done − failed`(T1 구조 검사로 음수 불가), wall p50·p95 선형 보간(`p/100 × (n−1)`, n=1이면 그 값 — 탐침 `(1.0,)` → 1.0), `None` → `not_measured`·`()` → `no_values`, `recovery.restarts` `None` → `not_measured`, `chunks.retries`는 항상 결측(실시간 `not_measured`·소급 `not_recorded_at_analysis_time`)이고 지표 키 없음. 점수 `len != candidates` → `inconsistent`가 `no_values`보다 먼저(5 → 7), counts는 언제나 값. `loudness.values` `None` → `no_values`(소급도). `resource` 순서 소급 → `supported=False`(값과 무관) → `None`. 소급 업로드의 download는 `not_applicable`(2가 3보다 먼저).
    키 철자 33개(17~33번)를 2절 표와 대조했다. 지표는 키 오름차순·`step == 0`·float, `RunPayload.missing`도 키 오름차순. LIVE_FULL 결측 태그는 `missing.chunks.retries` 하나·`missing_count=1`, 지표 29개(T4·T5 전).
  - **고칠 점(T4에서 함께)**: 시간 결측이 2절 우선순위를 두 경우에 어긴다. 시간 검사 실패·시작 없음 분기가 `_TIME_KEYS` 7개를 한꺼번에 `inconsistent`·`not_measured`로 덮어서 (a) 실시간 **업로드**의 `time.download_seconds`가 `not_applicable`(2번) 대신 `inconsistent`(5)·`not_measured`(6)가 되고, (b) D 결측일 때 `time.speed_x`가 `duration_missing`(4번) 대신 `inconsistent`·`not_measured`가 된다(탐침: UPLOAD_FAILED에서 단계를 비우거나 `extract < created`, LIVE_FULL에서 D `None` + 단계 비움·segmenting 없음).
    5절 "18~24 전체/모두"는 2절 순서에서 앞선 이유가 없는 단위로 읽는다(5절이 `not_measured`에 "(6번)"을 붙였고, 이 구현도 소급 업로드에는 이미 2번을 먼저 적용했다). T4에서 `payload.py`의 시간 분기를 고치고 `test_time_metrics_reject_out_of_order_stages`·`test_time_metrics_follow_stage_boundaries`에 업로드(단계 비움·순서 위반 → download `not_applicable`, 나머지 6개 `inconsistent`/`not_measured`, speed는 D 결측이므로 `duration_missing`)와 LIVE_FULL D `None` + 순서 위반 → speed `duration_missing` 경우를 더한다.
  - 사소한 점(수용): 시간·자원 결측 결정이 T2의 `_missing_reason` 한 곳이 아니라 `_time_metrics`·`_analysis_metrics` 분기에 흩어졌다(위 우선순위 어긋남의 원인) — T6 완전성 테스트 전까지 단위별 순서를 이 검토 탐침으로 고정해 둔다. 업로드에 `download_started_ms`가 있어도 무시하고 `not_applicable`(계약에 규정 없음, 수용).

### T4 구간 집계 지표를 092 이름 그대로 옮긴다
- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_tracking_payload.py::test_seg_metrics_copy_the_092_f1_facts, tests/test_tracking_payload.py::test_seg_duration_missing_collapses_range_metrics, tests/test_tracking_payload.py::test_seg_classifier_stub_marks_every_seg_unit, tests/test_tracking_payload.py::test_seg_inconsistent_measurement_marks_only_its_units, tests/test_tracking_payload.py::test_segment_labels_match_the_db_enum
- 수정 파일: src/setlister/tracking/payload.py, tests/test_tracking_payload.py
- 메모:
  - contract 6절 단위 34~44와 측정·음량 검사. 계산(합집합·스윕)을 구현하지 않는다. 사실을 옮기고 비율 `exclusive / D`만 나눈다.
  - `test_seg_metrics_copy_the_092_f1_facts`: LIVE_FULL에서 `seg_raw_s 39.0`, `seg_covered_s 23.9`, `seg_unclassified_s 1.5`, `seg_multi_label_s 6.5`, `seg_dup_same_s 1.0`, `seg_dup_cross_s 8.5`, `seg_dup_excess_s 9.5`, `seg_out_of_range_s 5.6`,
    `seg_singing_exclusive_ratio 22.4/25.4`, `seg_talk_exclusive_s 0.5`, `seg_humming_raw_s 1.0`, `seg_singing_count 2.0`, `seg_singing_short_count 2.0`, `seg_talk_p95_len_s 4.7`, `seg_loudness_delta 0.0`, `seg_failed_chunk_s 0.0`, `seg_processed_unclassified_s 1.5`,
    `pre_seg_covered_s 23.9`, `pre_seg_bgm_count 2.0`, `pre_` 키 35개. seg 지표 85개. BACKFILL은 `seg.pre_merge`·`seg.processed_unclassified`가 `not_recorded_at_analysis_time`, `seg_failed_chunk_s 5.0`.
  - `test_seg_duration_missing_collapses_range_metrics`: UPLOAD_FAILED — `seg_` 범위 키 25개가 없고 결측 태그 `missing.seg.range=duration_missing` **하나**, `seg_raw_s 0.0`·`seg_singing_count 0.0`, `seg.len.<l>` 4개 `no_values`,
    `seg.loudness_delta`·`seg.failed_chunk`·`seg.processed_unclassified`·`seg.pre_merge` `duration_missing`. LIVE_FULL의 D를 `nan`·`0.0`으로 바꾸고 커버리지를 D 결측 모양으로 바꿔도 같은 이유.
  - `test_seg_classifier_stub_marks_every_seg_unit`: LIVE_FULL `is_stub=True` → 단위 34~44(11개) 모두 `classifier_stub`, `seg_`·`pre_seg_` 키 0개, 다른 단위는 그대로.
  - `test_seg_inconsistent_measurement_marks_only_its_units`(parametrize): post `covered_seconds` 23.0, 라벨 raw 합 어긋남, D 유효인데 `clipped_seconds` None, `coverage.duration_seconds` ≠ D, `p50 > p95`, count 0인데 p5 값, `short_count > count`
    → 34~40 `inconsistent`, 41~44는 영향 없음. pre만 어긋나면 `seg.pre_merge`만 `inconsistent`. 음량 `delta` 1(26·26) 또는 `expected` 25 → `seg.loudness_delta=inconsistent`만. 허용 오차 경계: 항등식 차이 `1e-7`은 통과.
  - `test_segment_labels_match_the_db_enum`: `set(SEGMENT_LABELS) == {label.value for label in SegmentLabel}`이고 순서가 `("singing", "humming", "bgm", "talk")`.
- 커밋: feat(tracking): carry the 092 segment coverage facts into the run record
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`261f0db`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_payload.py` 113 passed(T3까지 92 + T4 21), `payload.py` 라인·브랜치 100%(425문·126분기), 두 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 102-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range fe2c393..261f0db` rc=0. RED(시간 5건·seg 21건 실패)와 전체 VERIFY 1558 passed·100%는 Codex 보고(`.agent-reports/102-T4.md`·`102-T4-verify.txt`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 6절 키↔사실 대응이 092 이름 그대로다 — `seg_dup_same_s ← same_label_duplicate_seconds`, `seg_dup_cross_s ← cross_label_duplicate_seconds`, `seg_dup_excess_s ← duplicate_excess_seconds`, 라벨 `clipped·union·exclusive`, `exclusive_ratio = exclusive / D`, `seg_singing_short_count`, `pre_` 35개. 계산(합집합·스윕)은 없고 비율만 나눈다. LIVE_FULL seg 지표 85개 값이 9절 F1과 같다.
    측정 검사 4종(D 일치·D 결측이면 범위 필드 모두 None, `Σ labels.raw`, 092 항등식 7개 + 라벨 `exclusive ≤ union ≤ clipped ≤ raw`, `span_statistics` count 0·백분위 순서·`short_count`)과 음량 검사(`expected == ceil(D)`, `delta == actual − expected`, `actual` None이면 `delta` None)가 계약과 같다. 허용 오차 1e-6, 차이 1e-7 통과.
    결측 순서: stub → 11단위 모두 `classifier_stub`(소급·D 결측보다 먼저), 소급 `seg.pre_merge` `not_recorded_at_analysis_time`(D 결측보다 먼저), D 결측 → `seg.range`·41~44 `duration_missing`(post 불일치보다 먼저), 불일치 → 34~40만(41~44 영향 없음)·pre 불일치 → 44만, None → 6번(실시간 `not_measured`, 소급 `not_recorded_at_analysis_time`), `count == 0` → `no_values`. `test_segment_labels_match_the_db_enum`이 DB `SegmentLabel`과 집합·순서를 대조한다(테스트에서만 import, `payload.py` import 규칙 유지).
  - **T3 조건 해소**: 시간 결측이 2절 순서를 따른다 — 업로드 `time.download_seconds`는 언제나 `not_applicable`(2번, 소급·시작 없음·순서 위반 모두), D 결측 `time.speed_x`는 `duration_missing`(4번, 시작 없음·순서 위반·wall 0보다 먼저), 소급은 D 결측이어도 `not_recorded_at_analysis_time`(3번). 나머지 시간 단위는 `setdefault`로 `inconsistent`·`not_measured`. 두 테스트에 업로드·LIVE_FULL D `None` 경우가 더해졌다.
    탐침(스크래치 스크립트, 커밋 안 함): 세 고정 입력과 소급 D 결측·소급 업로드·소급 stub·LIVE D `nan`(F1 커버리지 그대로 → 34~40 `inconsistent`, `seg.range` `duration_missing`)·음량 `expected` None·wall 0(D 유효 `empty_denominator`, D 결측 `duration_missing`)에서 지표 키 ⊆ `METRIC_KEYS`, 시간·seg 단위 완전성(R5) 위반 없음.
  - 사소한 점(수용): `_segment_metrics`가 D를 `metrics.get("media.duration_seconds")`로 받는다(시간 함수의 D 판정을 재사용, 같은 결과). count > 0인데 백분위 하나가 None인 경우는 전용 parametrize 사례가 없다(`_valid_stats`의 `len(values) == 3`가 막는다, 탐침으로 확인하지 않음). `assert value is not None`은 mypy 좁히기용으로 기존 `tracking` 코드와 같은 관례다.

### T5 인식 기록과 평가 불가 표시를 만든다
- 담당: Codex
- AC: AC-5
- 테스트: unit — tests/test_tracking_payload.py::test_recognition_suggest_metrics, tests/test_tracking_payload.py::test_recognition_off_and_absent, tests/test_tracking_payload.py::test_recognition_inconsistent_counts, tests/test_tracking_payload.py::test_runtime_status_controls_load_metrics, tests/test_tracking_payload.py::test_no_accuracy_metrics_without_verified_labels
- 수정 파일: src/setlister/tracking/payload.py, tests/test_tracking_payload.py
- 메모:
  - contract 7절 단위 16·45~49.
  - `test_recognition_suggest_metrics`: LIVE_FULL `recognition.candidates 2.0`, `ranked 1.0`, `skipped.no_window 0.0`·`empty 1.0`·`failed 0.0`, `suggestions_saved 3.0`, window p50 2.0·p95 2.9·max 3.0·sum 4.0, `load_seconds 4.0`, `memory_mib_after_load 1024.0`,
    태그 `recognition.runtime_status=ready`, `recognition.failure=none`. failure `IsolatedRankerError`면 그 이름.
  - `test_recognition_off_and_absent`: off(`candidates` 2, runtime (off)) → `recognition.candidates 2.0`, `recognition.counts`·`recognition.window`=`not_applicable`, load·memory `not_applicable`, runtime 태그 `off`.
    UPLOAD_FAILED·BACKFILL(None) → 16·45~49가 각각 `not_measured`·`not_recorded_at_analysis_time`. suggest인데 `window_seconds=()`·`ranked 0`·skipped (2,0,0)·`suggestions_saved 0` → `recognition.window=no_values`, counts는 값.
  - `test_recognition_inconsistent_counts`(parametrize): `ranked + Σskipped ≠ candidates`, `suggestions_saved > ranked × top_k` → `recognition.counts=inconsistent`(window는 길이만 맞으면 값). `len(window_seconds) ≠ ranked + empty + failed` → `recognition.window=inconsistent`만.
  - `test_runtime_status_controls_load_metrics`(parametrize `RUNTIME_STATUSES`): `off`·`rights_unconfirmed`·`bundle_missing`·`pending`·`bundle_invalid` → 48·49 `not_applicable`, `load_failed`·`ready`·`timed_out`이고 값 None → `not_measured`, 값 있음 → 값. runtime None → 16·48·49 `not_measured`.
  - `test_no_accuracy_metrics_without_verified_labels`: 세 고정 입력 모두 `eval.status=not_evaluable`, `eval.reason=no_verified_labels`이고 지표·파라미터 키에 `accuracy`·`precision`·`recall`·`top1`·`topk`·`user_confirmed`·`revision`·`agreement`가 들어간 것이 없다.
- 커밋: feat(tracking): record recognition stats and mark accuracy as not evaluable
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`68a3584`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_payload.py` 127 passed(T4까지 113 + T5 14), `payload.py` 라인·브랜치 100%(475문·148분기), 두 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 102-T5`·`Co-Authored-By: Codex`, `agent_scope.py --range 9247e92..68a3584` rc=0. RED(14 failed → 14 passed)와 전체 VERIFY 1572 passed·100%는 Codex 보고(`.agent-reports/102-T5.md`·`102-T5-verify.txt`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 7절 키 철자가 2절 표 45~49와 같다(`recognition.candidates`, `ranked`·`skipped.{no_window,empty,failed}`·`suggestions_saved`, `window_seconds.{p50,p95,max,sum}`, `load_seconds`, `memory_mib_after_load = bytes / 1048576`), 태그 `recognition.runtime_status ← status`·`recognition.failure ← failure 또는 none`.
    SUGGEST: 분모 `candidates`(`ranked + Σskipped`), `suggestions_saved > ranked × top_k` → `recognition.counts=inconsistent`, 창 호출 수 `ranked + empty + failed`와 길이가 다르면 `recognition.window=inconsistent`(`()`의 `no_values`보다 먼저 — 2절 5번 → 7번), 둘은 서로 독립. OFF → counts·window `not_applicable`, `candidates`는 값.
    `recognition is None` → 16·45~49 모두 6번(실시간 `not_measured`, 소급 `not_recorded_at_analysis_time` — 소급 사실은 T1 검사가 `recognition`을 막으므로 3번과 결과가 같다), `runtime is None` → 16·48·49 6번. 상태 5종 → 48·49 `not_applicable`(값이 있어도), `load_failed`·`ready`·`timed_out` → 값 또는 `not_measured`.
    평가: 태그 `eval.status=not_evaluable`·`eval.reason=no_verified_labels`만 있고 `METRIC_KEYS`·`PARAM_KEYS`·`TERMINAL_TAG_KEYS`에 정확도 계열(`accuracy`·`precision`·`recall`·`top1`·`topk`·`user_confirmed`·`agreement`·`rejection`) 키가 없다.
    탐침(스크래치 스크립트, 커밋 안 함): 세 고정 입력과 off·runtime None, suggest·`pending`인데 load 값 있음(48·49 `not_applicable`), counts·window 동시 불일치에서 인식 6단위 완전성(R5) 위반 없음, 지표 키 ⊆ `METRIC_KEYS`, 결측 태그 수 = `tracksync.missing_count`(BACKFILL 33 — 9절과 같은 수).
  - 사소한 점(수용): `_runtime_tags`가 `metrics`·`missing`을 바꾸면서 태그를 돌려준다(부수 효과 두 개 — 기존 `_segment_metrics`와 같은 `missing` 갱신 관례). `test_recognition_inconsistent_counts`의 불변식 위반은 `candidates`만 바꿔 만든다(`skipped` 변형 사례 없음, 같은 식이라 수용). `assert`는 mypy 좁히기용 관례.

### T6 허용 목록·완전성·결정성 게이트를 닫는다
- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_tracking_payload.py::test_payload_is_complete_and_deterministic, tests/test_tracking_payload.py::test_check_allowlist_rejects_records_outside_v1, tests/test_tracking_payload.py::test_payload_never_echoes_private_sentinels
- 수정 파일: src/setlister/tracking/payload.py, tests/test_tracking_payload.py
- 메모:
  - contract 8절 `PayloadAllowlistError`·`check_allowlist`(문구 7개, 검사 순서)와 `build_run_payload` 끝의 호출, 결정적 정렬, `RunPayload.missing`.
  - `test_payload_is_complete_and_deterministic`(세 고정 입력): `check_allowlist` 통과, 49개 단위가 각각 "키 전부 + 결측 태그 없음" 또는 "키 없음 + 결측 태그 하나", `RunPayload.missing`과 `missing.*` 태그가 같은 내용, `tracksync.missing_count`가 그 수,
    LIVE_FULL 결측 정확히 `{"chunks.retries": "not_measured"}`·파라미터 15·지표 126·종료 태그 10, BACKFILL 결측 33개(contract 9절 목록과 같은 집합), 두 번 만든 결과의 `model_dump_json()`과
    `json.dumps(record.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))`가 같다. `record.metrics` 키가 오름차순, 모든 `step == 0`.
  - `test_check_allowlist_rejects_records_outside_v1`(parametrize): LIVE_FULL 결과를 고쳐 — 시작 태그 하나 더/덜, 파라미터 `title.x`, 태그 `extra.tag`, 지표 `foo`, 같은 지표 두 번, 단위 일부 키 삭제, 값 있는 단위에 결측 태그 추가, 값·결측 둘 다 없는 단위, 결측 값 `zero`, `missing_count` 틀림, 251자 태그 값
    → 각각 계약 문구의 `PayloadAllowlistError`이고 메시지에 넣은 키·값 원문이 없다.
  - `test_payload_never_echoes_private_sentinels`: 세 고정 입력 결과의 시작 태그·기록·결측 전체를 JSON으로 만든 문자열에 `PRIVATE-102`, `example.invalid`, `@example`, `http`가 없다.
    사실의 자유 문자열 자리 5개(분류기 모델, 인식 모델, Git SHA, 체크포인트·카탈로그 SHA, 실패 이름)에 `PRIVATE-102`·`x@example.invalid`·`https://example.invalid/a`를 넣으면 모두 `ValidationError`(T1과 겹쳐도 게이트로 다시 고정).
- 커밋: feat(tracking): gate the run payload on the v1 allowlist and completeness
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`948a539`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_payload.py` 142 passed(T5까지 127 + T6 15), `payload.py` 라인·브랜치 100%(500문·164분기), 두 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 102-T6`·`Co-Authored-By: Codex`, `agent_scope.py --range a0af9c4..948a539` rc=0. RED(15 failed — `check_allowlist`·`PayloadAllowlistError` 미정의 → 15 passed)와 전체 VERIFY 1587 passed·100%는 Codex 보고(`.agent-reports/102-T6.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `PayloadAllowlistError(ValueError)`, `check_allowlist` 문구 7개가 8절 표와 글자 그대로이고 검사 순서도 같다(시작 태그 집합 `!=` → 파라미터 ⊆ → 태그 ⊆ → 지표 ⊆·중복(`len(set) != len(list)`) → 완전성 → 결측 이유·`missing_count` → 250자). 문구에 키·값 원문이 없다.
    완전성은 단위마다 "결측 태그 있음 → 키 0개, 없음 → 키 전부"를 `present ∩ unit.keys` 크기로 본다(2절 단위 키끼리·고정 태그와 겹치지 않으므로 충분 — 부분·동시·둘 다 없음 세 경우 모두 잡힘). 알 수 없는 `missing.<x>` 태그는 앞의 태그 허용 목록 검사가 먼저 막는다. `MissingReason` 포함 검사는 Python ≥3.12 `StrEnum` 값 검사로 맞다.
    `build_run_payload` 끝에서 `check_allowlist(opening_tags, record)`를 잡지 않고 부르며, `params`·`tags`·`missing` 키 오름차순·지표 키 오름차순·`step=0`이 유지된다.
    테스트: 세 고정 입력 통과, 49단위 정확히 하나, `RunPayload.missing == missing.* 태그`, `missing_count`, LIVE_FULL 결측 `{"chunks.retries": "not_measured"}`·파라미터 15·지표 126·종료 태그 10, BACKFILL 결측 33개를 9절 목록 집합(파라미터 14 + 시간 7 + 4 + seg 2 + 인식 6)으로 단언, `model_dump_json()`·정규 JSON 같음.
    거절 13경우(메모 11 + 시작 태그 덜·251자 파라미터)는 메시지를 `==`로 단언해 원문 미포함을 고정한다. 감시 문자열 4개가 세 결과 JSON에 없고, 자유 문자열 자리 6곳 × 감시 값 3개가 해당 경로의 `ValidationError`다.
  - 사소한 점(수용): 결정성 테스트는 같은 `facts` 객체로 두 번 빌드한다(고정 입력이 매번 새 객체라는 것은 T1이 고정했고, 빌더는 사실을 바꾸지 않으므로 결과 같음). 시작 태그 값은 250자 검사 대상이 아니다(8절 표가 파라미터·태그만 규정, 시작 태그 값은 형식으로 짧음).

### T7 가장 큰 기록이 한 묶음으로 outbox에 들어감을 확인한다
- 담당: Codex
- AC: AC-7
- 테스트: integration — tests/test_tracking_payload_outbox.py::test_largest_payload_fits_one_batch, tests/test_tracking_payload_outbox.py::test_payload_enters_the_outbox_once
- 유형: 확인 테스트 — T6까지 구현된 빌더와 099 outbox·094 `split_batch`의 조합을 확인한다. 처음부터 통과하는 것이 정상이며 보고서에 `RED N/A — 확인 테스트`를 쓴다.
  대신 테스트가 실제로 잡는지 한 번 보인다: 요청 수 기대값을 `2`로, `CONFLICT` 기대를 `DUPLICATE`로 잠깐 바꿔 각각 실패하는 것을 확인하고 되돌린다(명령·실패 요약을 보고서에 남김, 커밋에는 원래 단언만).
- 수정 파일: tests/test_tracking_payload_outbox.py
- 메모:
  - 제품 코드를 바꾸지 않는다(테스트만). 바꿔야 하면 멈추고 보고한다. 단언을 느슨하게 만들어 통과시키지 않는다 — 아래 기대값이 맞지 않으면 멈추고 보고한다.
  - `test_largest_payload_fits_one_batch`(parametrize 2경우):
    (a) LIVE_FULL 그대로, (b) "가장 큰" 변형 = `live_full_facts()`의 `classifier.models`를 서로 다른 49자 `ModelId` 4개(예: `f"{c * 32}@{'1' * 16}"`, `c`는 `a`·`b`·`c`·`d`)로 바꿔 `AnalysisFacts.model_validate`로 다시 만든 사실.
    각각 → `split_batch(record.params, {**record.tags, "tracksync.outcome": outcome.value}, [Metric(key=m.key, value=m.value, timestamp=end_time_ms, step=0) for m in record.metrics], run_id="r1")`가 **요청 1개**이고 모든 파라미터·태그 값 길이 ≤ 250.
    (b)에서만 `classifier.model` 값이 199자(4 × 49 + 3, `+`로 이은 오름차순)이고 파라미터·태그 값 중 가장 길다고 단언한다. (a)에는 199자 단언을 하지 않는다(`classifier.model=panns@1`).
    (b)의 결측은 (a)와 같다(`{"chunks.retries": "not_measured"}`), 파라미터 15·지표 126.
  - `test_payload_enters_the_outbox_once`: `tmp_path`에 `make_outbox_engine` → `ensure_outbox_schema` → `TrackingOutbox`. 고정 입력마다 다른 분석 키와 그 사실의 문맥을 쓴다:

    | 고정 입력 | `analysis_key` | `run_kind` | `start_time_ms` |
    |---|---|---|---|
    | LIVE_FULL | `"0123456789abcdef" * 2` | `RunKind.LIVE` | `T0 + 60000` |
    | UPLOAD_FAILED | `"1" * 32` | `RunKind.LIVE` | `T0 + 30000` |
    | BACKFILL | `"2" * 32` | `RunKind.BACKFILL` | `T0 + 2592000000` |

    `run_kind`·`start_time_ms`는 상수로 적지 말고 `facts.context.run_kind`·`facts.context.registered_ms`에서 가져오고, 표 값과 같은지 함께 단언한다. `run_name=f"analysis-{key[:8]}"`, `RunOpening(analysis_key, run_kind, run_name, start_time_ms, tags=payload.opening_tags)`,
    `TerminalEvent(outcome=payload.outcome, end_time_ms=payload.end_time_ms, record=payload.record)`, `now_ms=facts.as_of_ms`로 `add_terminal` → `ADDED`(099 3절 검증 통과).
    같은 고정 입력 함수로 사실을 **새로** 만들어 다시 빌드해 넣으면 `DUPLICATE`.
    충돌 변형: 같은 고정 입력의 `model_dump()`에서 `tracks.suggestions_total`만 `+1` 해 `AnalysisFacts.model_validate`로 만든 사실(세 고정 입력 모두 구조 검사 통과 — `suggestions_total`에는 3절 구조 규칙이 없다)을 같은 키에 넣으면 `CONFLICT`이고,
    그 뒤 `events(key)`의 terminal 이벤트가 정확히 1개이고 그 `terminal`이 첫 `TerminalEvent`와 같다(첫 기록 유지). 세 키 모두 `snapshot(key)`이 있고 `opening.run_kind`·`start_time_ms`가 표와 같다. 끝에서 `engine.dispose()`.
    (설계 탐침, 커밋 안 함: 세 고정 입력 모두 `ADDED → DUPLICATE → CONFLICT`, (b) 요청 1개·`classifier.model` 199자·최대 값 199자·지표 126.)
- 커밋: test(tracking): prove the v1 run payload fits one batch and the outbox
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`47afbae`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_payload_outbox.py` 3 passed(`--no-cov`, 격리 실행), 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음, 변경 파일 1개(태스크 표와 같음, 제품 코드 변경 없음), 트레일러 `Task: 102-T7`·`Co-Authored-By: Codex`, `agent_scope.py --range 8447d7a..47afbae` rc=0. RED는 `N/A — 확인 테스트`(태스크 지시대로), 전체 VERIFY 1590 passed·100%(TOTAL 5867문·1270분기)는 Codex 보고(`.agent-reports/102-T7.md`·`102-T7-verify.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: (a) LIVE_FULL·(b) 가장 큰 변형(`d`·`c`·`b`·`a` 역순 49자 `ModelId` 4개 → 오름차순 `+` 연결 199자가 파라미터·태그 값 중 최장) 모두 `split_batch` 요청 1개이고 요청의 `params`·`tags`(`tracksync.outcome` 포함)·`metrics`가 입력과 `==`(정확한 스냅샷), 파라미터 15·종료 태그 10·지표 126, 결측 `{"chunks.retries": "not_measured"}`, 값 ≤ 250자. (a)는 `classifier.model=panns@1`만 단언(199자 단언 없음).
    outbox: `tmp_path` 파일 하나에 세 고정 입력을 표의 키로 넣고, `run_kind`·`start_time_ms`를 `facts.context`에서 가져와 표 값과 함께 단언. 각각 `ADDED` → 새로 만든 사실 `DUPLICATE` → `suggestions_total + 1` 변형 `CONFLICT`, 그 뒤 terminal 이벤트가 첫 `TerminalEvent` 하나뿐(첫 기록 유지 — 필터가 비면 `[]`라 실패하므로 빈 통과 없음). 세 키 `snapshot`의 `run_kind`·`start_time_ms`가 표와 같고 `finally`에서 `engine.dispose()`.
    반례 재현(스크래치 복사본, 저장소 변경 없음): 요청 수 기대 `2` → 두 경우 `assert 1 == 2`, `CONFLICT` 기대를 `DUPLICATE` → outbox 테스트 실패(3 failed). Codex 보고의 임시 반례·원복 기록과 같다.
  - 사소한 점(수용): 변형을 공통 규칙의 `model_copy(update=...)` 대신 `model_dump()` → `model_validate`로 만든다 — T7 메모가 이 방식을 지정했고 재검증을 거치므로 맞다. 첫 호출의 `facts` 객체로 충돌 변형을 만든다(빌더가 사실을 바꾸지 않음).
