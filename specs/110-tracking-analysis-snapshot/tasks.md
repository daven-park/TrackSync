# 110 태스크

이 스펙의 태스크는 T1~T3이다. 제품 파일은 `src/setlister/pipeline/analysis_snapshot.py`(새) 하나만,
테스트는 `tests/analysis_snapshot_fixtures.py`(새)·`tests/test_analysis_snapshot.py`(새)·`tests/test_analysis_snapshot_facts.py`(새)·`tests/test_analysis_snapshot_artifacts.py`(새)만 바꾼다(모두 unit, in-memory SQLite).
기록기 배선·`ingest`·`api/main.py`·앱 설정·Dev·인식 활성화는 spec.md "범위 밖(다음 경계)" B1~B8이다. **기록은 켜지 않고 101 G-Z5는 닫힌 채로 남는다.**

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~6절에서 **그대로 복사**한다. 7절은 범위가 아니다.
- 기준: `86ef1be`(109 Done) 위 110 설계 커밋. spec.md "결정 기록"(위치 `setlister.pipeline`, 열 단위 읽기, 기존 행 모델 재사용, `pre_merge`·`mixed` 거절, 시각·stub·자원 지원은 호출자 인자)을 따른다.
  **미결 사항 없음 — T1부터 순서대로 시작한다.** spec B2·B5·B8은 다음 단계 결정이며 이 태스크들을 막지 않는다.
- **수정 파일이 아닌 것**: `src/setlister/tracking/*`, `src/setlister/pipeline/segment_facts.py`·`segment_audit.py`·`recognition_facts.py`, `src/setlister/recognition/*`·`segmentation/*`,
  앱 파일(`ingest/*`·`api/*`·`db/*`), `scripts/*`, 기존 테스트와 도우미(`tests/tracking_payload_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/segment_facts_fixtures.py`는 import만),
  `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- 테스트 티어: 네 새 파일 모두 `pytestmark = pytest.mark.unit`(CONTRIBUTING 5.2: in-memory SQLite는 unit). 파일 DB·`data/`·`.env`·네트워크·서브프로세스·`TestClient` 없음.
  공통 입력은 `tests/analysis_snapshot_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지). 원문 자리에는 합성 `SECRET`만 넣는다.
- 수 비교: 계산된 float는 `pytest.approx(…, abs=1e-9, rel=0)`, 옮긴 값·정수·문자열·`None`·결측 이유는 `==`.
- 백엔드 VERIFY: `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. 실제 DB·`data/`·`.env`·네트워크·포트·e2e를 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 새 pydantic 모델은 `AnalysisSnapshot` 하나. 로그·시계·환경 변수 금지. 세션에 쓰기·`commit`·`flush`·`rollback` 금지.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T1 |
| AC-5 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |

## 태스크

### T1 종료된 분석의 저장 결과를 원문 없이 한 번에 읽는다
- 담당: Codex
- AC: AC-1, AC-2, AC-5
- 테스트: unit — tests/test_analysis_snapshot.py::test_s1_snapshot_matches_the_stored_rows, tests/test_analysis_snapshot.py::test_reading_twice_gives_the_same_snapshot_and_ignores_other_analyses, tests/test_analysis_snapshot.py::test_read_is_select_only_and_never_names_private_columns, tests/test_analysis_snapshot.py::test_non_terminal_or_missing_source_is_none_after_one_select, tests/test_analysis_snapshot.py::test_empty_and_upload_snapshots, tests/test_analysis_snapshot.py::test_segment_stage_follows_096, tests/test_analysis_snapshot.py::test_corrupt_rows_raise_without_echoing_input, tests/test_analysis_snapshot.py::test_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/analysis_snapshot.py, tests/analysis_snapshot_fixtures.py, tests/test_analysis_snapshot.py
- 메모:
  - contract 3절 `AnalysisSnapshot`·`TERMINAL_STATUSES`·`read_analysis_snapshot`만. `epoch_ms`·사실 조립은 T2. 모듈 docstring: `"""Read a finished analysis from the app DB into tracking facts, without its titles or links."""`.
  - 도우미(contract 6.1절): `SECRET`·`CREATED`·`UPDATED`, `memory_db`, `capture_sql`, `add_source`, `seed_s1`, `seed_s2`. T0는 `tests.tracking_payload_fixtures`에서 import.
  - `test_read_is_select_only_and_never_names_private_columns`: S1 읽기의 캡처 문장 5개가 모두 `SELECT`로 시작, 2절 금지 토큰 0건, `tracks.title IS NOT NULL`을 지운 문자열에 `tracks.title` 0건, 읽은 뒤 `session.new`·`dirty`·`deleted`가 빔, `SECRET not in snapshot.model_dump_json()`.
  - `test_segment_stage_follows_096`: 6.3절 `pre_merge`·`mixed`와 S1 `post_merge`·S2 `empty`(parametrize 가능).
  - `test_corrupt_rows_raise_without_echoing_input`: 6.3절 음량 네 가지·트랙 점수 1.5 → `ValidationError`, 점수 경우 `"1.5" not in str(exc)`. `PANNs@1.0`·음량 `[50, 101]`은 **읽기가 성공**함을 확인(거절은 T2·T3).
  - `test_module_imports_and_dependency_direction`: `ast`로 새 모듈 import 집합이 contract 1절 목록의 **부분집합(`<=`)**(T1은 쓰는 것만 import — F401), `src/setlister/{ingest,api,db,tracking,segmentation,recognition}/**`에 `setlister.pipeline.analysis_snapshot` import 0건(상대 import 해석 포함).
    109 `tests/test_recognition_facts.py`의 `ast` 도우미를 복사해 이 파일 안에 둔다. T3에서 `==`로 올린다.
- 커밋: feat(analysis-snapshot): read a finished analysis without its private text
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`7fe18bc`. Claude 독립 검토 통과(조건 없음): `test_analysis_snapshot.py`·`test_architecture.py` 33 passed(`--no-cov`), 새 세 파일 `ruff check`·`ruff format --check`·`mypy` 통과, 변경 파일 3개(태스크 `수정 파일`과 같음), `agent_scope.py --range 3375ac9..7fe18bc` rc=0, 트레일러 `Task: 110-T1`·`Co-Authored-By: Codex`, 추가 줄의 `flush`·`commit`은 테스트 시드에만 있고 `Any`·`# type: ignore`·`model_construct`·로그·시계·환경 변수 없음. RED(모듈 없음 ImportError)·GREEN 21 passed·전체 VERIFY 2251 passed·100%(TOTAL 7367문·1650분기, 새 모듈 44문·6분기 100%)·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/110-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-1 — 읽기는 계약 2절 열 단위 `select` 5개(소스 → 청크 → 구간 → 트랙+추천 개수 한 SELECT → 음량), 비종료 다섯 상태·없는 id는 SELECT 1개 뒤 `None`, 캡처 SQL이 모두 `SELECT`이고 금지 토큰 14개 0건(`tracks.title`은 `IS NOT NULL` 안에서만), 읽은 뒤 `new`·`dirty`·`deleted` 빔, 스냅샷 JSON에 `SECRET` 없음, 두 번 읽기 `==`, 다른 분석 트랙·추천 무시. AC-2 — 단계 네 가지 parametrize, 음량 `[True, 3]`·`[1.5]`·`["x"]`·`{"a": 1}`·트랙 점수 1.5 거절(`input_value`·`1.5` 미포함), `PANNs@1.0`·`[50, 101]`은 읽기 성공. AC-5 — import가 계약 1절의 부분집합(T3에서 `==`), 여섯 패키지에서 새 모듈 import 0건(상대 import 해석).
    탐침(제품 미수정, 합성 in-memory 행만): (1) 다른 분석을 S1 **앞에** 넣어도 스냅샷 `==`(테스트는 뒤만 다룸). (2) 손상 음량 다섯 가지(`SECRET` 문자열 포함) 오류 문자열에 입력값 없음. (3) 호출자 세션에 대기 중인 트랙이 있어도 `no_autoflush`로 SELECT 5개만, 대기 객체 유지·스냅샷에 미포함(커밋된 상태만 읽음). (4) 트랙 `end < start`는 `ValidationError`(입력값 미포함). (5) 변이체를 임시 복사본에 적용: 트랙 제목 값 읽기 → 1 failed(가림 테스트), 추천 조인 조건 오류 → 2 failed, `pre_merge`를 `post_merge`로 → 1 failed. 테스트가 세 갈래를 모두 잡는다.
  - 사소한 점(수용): `no_autoflush`는 계약에 없지만 "flush 금지"를 강화한다. 096 `ChunkRow`는 `end_time < start_time` 청크를 받는다(선행 모델, 110 범위 밖 — 108 `segment_facts`가 그대로 계산). `_imports`의 `path.parts.index("setlister")`는 체크아웃 경로에 `setlister` 디렉터리가 있으면 잘못 해석될 수 있다(현재 경로에서는 정상). **T2 시작 가능.**

### T2 스냅샷을 102 Run 사실로 조립하고 저장되지 않은 측정은 비운다
- 담당: Codex
- AC: AC-3
- 시작 조건: T1 커밋
- 테스트: unit — tests/test_analysis_snapshot_facts.py::test_live_s1_payload_marks_unstored_measurements_not_measured, tests/test_analysis_snapshot_facts.py::test_backfill_s1_payload_has_the_same_values_and_backfill_reasons, tests/test_analysis_snapshot_facts.py::test_upload_failure_payload_missing_reasons, tests/test_analysis_snapshot_facts.py::test_unmerged_segments_are_refused, tests/test_analysis_snapshot_facts.py::test_structural_violations_raise_validation_error, tests/test_analysis_snapshot_facts.py::test_epoch_ms_reads_naive_as_utc_and_drops_sub_milliseconds
- 수정 파일: src/setlister/pipeline/analysis_snapshot.py, tests/analysis_snapshot_fixtures.py, tests/test_analysis_snapshot_facts.py
- 메모:
  - contract 4절 `UnmergedSegmentsError`·`epoch_ms`·`snapshot_analysis_facts`. 사실은 표 그대로, 102 빌더·결측 규칙은 건드리지 않는다.
  - 도우미 덧붙임: `live_facts`, `backfill_facts`, `upload_live_facts`(6.1절 인자 그대로).
  - 기대값은 contract 6.4절 그대로: S1 실시간 결측 32개 키 집합·이유, 파라미터 1개·지표 66개·태그 39개와 나열된 지표 값, 소급 결측 32개(같은 키)·지표 동일·종료 태그 두 개, S2 결측 44개(이유별 개수와 키).
    결과 `RunPayload.model_dump_json()`에 `SECRET` 없음.
  - `test_unmerged_segments_are_refused`: `pre_merge`·`mixed` 스냅샷, `str(exc) == "stored segments are not a merged result"`, `isinstance(exc, ValueError)`.
  - `test_structural_violations_raise_validation_error`: `PANNs@1.0`, 모델 5종(문구 포함).
- 커밋: feat(analysis-snapshot): assemble 102 run facts from the stored analysis only
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`5a1048f`. Claude 독립 검토 통과(조건 없음): `test_analysis_snapshot_facts.py`·`test_analysis_snapshot.py`·`test_architecture.py` 40 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·`mypy` 통과, 변경 파일 3개(태스크 `수정 파일`과 같음), `agent_scope.py --range 1c0439e..5a1048f` rc=0, 트레일러 `Task: 110-T2`·`Co-Authored-By: Codex`, 추가 줄에 `Any`·`# type: ignore`·`model_construct`·로그·시계·환경 변수 없음(`commit`은 테스트 시드에만). RED(`epoch_ms` ImportError)·GREEN 7 passed·전체 VERIFY 2258 passed·100%(TOTAL 7380문·1652분기, 새 모듈 57문·8분기 100%)·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/110-T2-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-3 — `snapshot_analysis_facts`가 계약 4절 표와 한 줄씩 같다(`StageTimes()`, 분류기 설정 None, `wall_seconds`·`recovery_restarts`·`resource`·`recognition` None, `segment_facts(pre_merge=None)`). S1 실시간 결측 32개 `not_measured`·파라미터 1개·태그 39개·지표 66개와 나열 값, 소급 같은 32개 `not_recorded_at_analysis_time`·지표 동일·`terminal_at_source`·`analysis_terminal_at`, S2 결측 44개(28·1·7·7·1), `pre_merge`·`mixed` 거절 문구·`ValueError` 하위, `PANNs@1.0`·모델 5종 `ValidationError`, `epoch_ms` naive·+09:00·μs 999·123999 경계. 세 페이로드 JSON에 `SECRET` 없음.
    탐침(제품 미수정, 합성 in-memory 행만): (1) 같은 세션 두 번 읽기 → 사실·페이로드 `==`(재조정 `DUPLICATE` 전제). (2) 실시간과 소급 사실의 차이는 `context.run_kind`·`registered_ms`·`as_of_ms`·`resource_supported`뿐(측정·구간·트랙 동일). (3) `embedding` 트랙(추천 2개) 추가 → `auto_titled 1`·`with_suggestions 2`·`suggestions_total 5`·후보 점수 불변(계약대로 모든 트랙 대상, 후보만 점수). (4) 청크는 있고 구간이 없는 `failed`(`finalize_source` 앞 실패) → 예외 없이 결측 37개(`no_values` 5 + 나머지 `not_measured`). (5) 점수 None 후보 → `null_count 1`. (6) `epoch_ms`: 1970 이전은 내림(-1), +09:00 μs 999·−05:00 → `T0`, aware `created_at` 태그 UTC. (7) 음수 `registered_ms` → `ValidationError`. (8) 변이체(임시 복사본): `mixed` 허용·aware 미변환·`resource_supported` 고정·음량 길이 제거는 테스트가 잡는다.
  - 사소한 점(수용, 막지 않음): 변이체 `auto_titled=0`·추천 개수를 후보만 세기·점수를 모든 트랙에서 세기는 **살아남는다** — 6.1절 S1에 `embedding` 트랙과 추천 있는 비후보가 없어서다. 구현은 탐침 (3)으로 계약과 같음을 확인했다. 다음에 테스트를 손볼 때 S1 밖 합성 스냅샷 하나(`embedding` + 추천)로 보강할 수 있다(T3 범위 아님, 계약 변경 없음). **T3 시작 가능.**

### T3 같은 스냅샷으로 104 artifact 사실을 만든다
- 담당: Codex
- AC: AC-4, AC-5
- 시작 조건: T2 커밋
- 테스트: unit — tests/test_analysis_snapshot_artifacts.py::test_artifact_missing_parts_follow_104, tests/test_analysis_snapshot_artifacts.py::test_rows_and_histogram_come_from_the_snapshot, tests/test_analysis_snapshot_artifacts.py::test_bundle_carries_no_private_text, tests/test_analysis_snapshot_artifacts.py::test_out_of_range_loudness_blocks_only_the_artifact, tests/test_analysis_snapshot_artifacts.py::test_invalid_analysis_key_is_refused, tests/test_analysis_snapshot.py::test_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/analysis_snapshot.py, tests/analysis_snapshot_fixtures.py, tests/test_analysis_snapshot.py, tests/test_analysis_snapshot_artifacts.py
- 메모:
  - contract 5절 `snapshot_artifact_facts`. 키는 `tests.tracking_artifact_fixtures.LIVE_KEY`.
  - 기대값 contract 6.5절: 부분 결측 세 줄, S1 히스토그램 칸 8·18, S2 빈 히스토그램(결측 아님), 구간 행 순서·`label` `str`, `tracks == snapshot.tracks`, 번들 11개 파일에 `SECRET` 없음, 음량 101은 Run 성공·artifact `ValidationError`(`"101"` 없음), 잘못된 키 거절.
  - `test_module_imports_and_dependency_direction`의 import 비교를 contract 1절 목록과 **`==`**로 올린다(테스트 파일 수정은 이 한 줄 범위).
- 커밋: feat(analysis-snapshot): build 104 artifact facts from the same snapshot
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`5f470e2`. Claude 독립 검토 통과(조건 없음): `test_analysis_snapshot_artifacts.py`·`_facts.py`·`test_analysis_snapshot.py`·`test_architecture.py` 45 passed(`--no-cov`), 변경 파일 `ruff check`·`ruff format --check` 통과, `mypy` 113 files 통과, 변경 파일 3개(태스크 `수정 파일`의 부분집합 — 도우미는 바꾸지 않고 테스트 파일 안 fixture로 S1·S2를 읽음), `agent_scope.py --range eb9b16a..5f470e2` rc=0, 트레일러 `Task: 110-T3`·`Co-Authored-By: Codex`, 추가 줄에 `Any`·`# type: ignore`·`model_construct`·로그·시계·환경 변수 없음(`commit`은 테스트 시드에만), 110 전체(`3375ac9..HEAD`)에서 의존성·락파일·`tracking`·`ingest`·`api`·`db`·`docs` 변경 0. RED(`snapshot_artifact_facts` ImportError)·GREEN 6 passed·전체 VERIFY 2263 passed·100%(TOTAL 7383문·1652분기, 새 모듈 60문·8분기 100%)·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/110-T3-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-4 — `snapshot_artifact_facts`가 계약 5절과 한 줄씩 같다(`SegmentRow` 필드 대응·`label.value`·스냅샷 순서, `tracks=snapshot.tracks`, `loudness=snapshot.loudness`, 히스토그램은 `analysis.tracks.candidate_scores`를 `score_histogram` → `model_dump(mode="json")` → `ScoreHistogramFacts.model_validate`, 다시 조립하지 않음, 예외를 잡지 않음). 6.5절 부분 결측 세 줄 `==`, S1 칸 8·18·`missing 0`, S2 20칸 0·`missing 0`, 8행 `label` `str`, 번들 11개 파일에 `SECRET` 없음, 음량 101은 Run 성공(`loudness.values 2`)·artifact `ValidationError`(`"101"` 미포함), `"not-a-key"` 거절. AC-5 — import 집합이 계약 1절과 `==`, 여섯 패키지에서 새 모듈 import 0건.
    탐침(제품 미수정, 합성 in-memory 행만, `.agent-reports/110-T3-probe/test_probe_110_t3.py`·`probe.log`, 4 passed): (1) **T2 검토의 빈칸 보강** — S1에 `embedding` 곡 D(점수 0.77·추천 2)와 추천 있는 비후보 `manual` 곡 E(점수 0.13·추천 1)를 더함 → 읽기 SELECT 5개, 트랙 5개 `(start, id)` 순, 실시간·소급 모두 `candidates 2`·`auto_titled 1`·`with_suggestions 3`·`suggestions_total 6`·`candidate_scores (0.42, 0.9)`·지표 `score.singing.count 2`·`p50 ≈ 0.66`. T2의 살아남은 변이체 세 가지(`auto_titled=0`·추천을 후보만 세기·점수를 모든 트랙에서 세기)는 이 값과 다르다. (2) 같은 스냅샷 artifact: 히스토그램 칸 8·18만(비후보 칸 2·15 없음), `tracks` 5개 `==`, 부분 결측 `chunk_wall`만, 번들 11개·`model_dump_json()`에 `SECRET` 없음. (3) 후보 점수 None·0.0·1.0 → `missing 1`, 칸 0·19. (4) 잘못된 키 네 가지(형식 밖·대문자·길이 초과·빈 문자열)는 artifact만 `ValidationError`이고 오류 문자열에 키 없음, 같은 스냅샷의 Run 페이로드는 성공.
  - 사소한 점(수용, 막지 않음): S1·S2 fixture가 도우미가 아닌 테스트 파일 안에 있다(공통 입력은 도우미의 시드 함수 그대로라 규칙 위반 아님). (1)의 보강은 탐침에만 있고 추적 테스트에는 없다 — 다음에 테스트를 손볼 때 옮길 수 있다(계약 변경 없음). **T1~T3 완료, spec-verify 시작 가능.**
