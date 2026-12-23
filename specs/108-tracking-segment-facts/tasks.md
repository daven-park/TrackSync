# 108 태스크

이 스펙의 태스크는 T1~T4다. 제품 파일은 `src/setlister/pipeline/segment_audit.py`(096 공개 함수 3개)와 `src/setlister/pipeline/segment_facts.py`(새)만,
테스트는 `tests/segment_facts_fixtures.py`(새)·`tests/test_segment_audit_intervals.py`(새)·`tests/test_segment_facts.py`(새)·`tests/test_segment_facts_payload.py`(새)만 바꾼다(모두 unit).
파이프라인 연결(Z2)·`api/main.py`·Dev는 spec.md "후속 연동"이다. **기록은 켜지 않고 101 G-Z5는 닫힌 채로 남는다.**

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~5절에서 **그대로 복사**한다. 6절은 범위가 아니다.
- 기준: `8d9e50c`(A+D 병합, 게이트 1999 passed·100%) 위 108 설계 커밋. spec.md "결정 기록"의 총괄 D1(어댑터에서만 잔차 정규화)·D2(pipeline 어댑터 + 096 공개 구간 함수)·D3(F = 실패 − 완료, 092 창별 재사용)를 따른다.
  **미결 사항 없음 — T1부터 순서대로 시작한다.**
- **수정 파일이 아닌 것**: `src/setlister/segmentation/*`(092), `src/setlister/tracking/*`(102 포함), 096 CLI·DB 읽기·리포트 모델, 앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`),
  기존 테스트와 도우미(102 `tracking_payload_fixtures`·096 `segment_audit_fixture`는 import만, 096 `test_segment_audit_*` 네 파일은 무수정), `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/`.
  바꿔야 할 것 같으면 멈추고 보고한다.
- 테스트 티어: 네 새 테스트 파일 모두 `pytestmark = pytest.mark.unit`(파일·DB·네트워크 없음). 공통 입력은 `tests/segment_facts_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지).
- 수 비교는 `pytest.approx(…, abs=1e-9, rel=0)`(4.6절만 `abs=1e-6, rel=0`), 정수·`None`·튜플 길이는 `==`. 092 원값 음수 단언은 정확한 `==`(계약 4절 값).
- 백엔드 VERIFY: `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. 실제 DB·`data/`·`.env`·네트워크·포트·e2e를 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 새 pydantic 모델·Protocol을 만들지 않는다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T2 |
| AC-6 | T4 |

## 태스크

### T1 096의 실패 전용 구간과 창별 커버리지를 공개 함수로 뽑아 함께 쓴다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_segment_audit_intervals.py::test_failed_only_intervals_match_the_hand_table, tests/test_segment_audit_intervals.py::test_failed_only_intervals_are_missing_without_chunks_bounds_or_duration, tests/test_segment_audit_intervals.py::test_window_coverages_reuse_segment_coverage_per_window (+ 096 `test_segment_audit_*` 네 파일 무수정 통과)
- 수정 파일: src/setlister/pipeline/segment_audit.py, tests/segment_facts_fixtures.py, tests/test_segment_audit_intervals.py
- 메모:
  - contract 3.1절: `failed_only_intervals`(규칙 1~5), `failed_only_seconds`, `window_coverages`. `_failed_only_seconds`는 지운다. `_chunk_evidence`·`_overlap_attribution`은 공개 함수를 부른다(5절 보존 규칙). 쓰이지 않게 된 `product` import는 뺀다.
  - 도우미(contract 4절): `f1_spans()`, `chunk(index, status, start, end)`, `regression_spans()`(T2에서 써도 여기서 만들어도 된다). `ChunkStatus` 값으로 상태를 넣는다.
  - `test_failed_only_intervals_match_the_hand_table`(parametrize P1~P9·E1·E6, 4.1·4.2절): 구간 튜플을 원소별 `approx`, `failed_only_seconds(결과)`가 표의 `failed_chunk_seconds`. P5·P6·P9·E6은 `== ()`, `failed_only_seconds(()) == 0.0`.
    결과가 서로소·시작 순·길이 양수인지도 본다. D는 `segment_coverage(spans, D).duration_seconds`로 만든다(E1은 빈 구간·D 10.0).
  - `test_failed_only_intervals_are_missing_without_chunks_bounds_or_duration`(parametrize E2~E5): `is None`. E3은 끝 `None`·시작 `None` 두 경우, E5는 D `0.0`·`-1.0`·`nan`·`inf`를 092로 검증한 값(`None`)을 넘긴다.
  - `test_window_coverages_reuse_segment_coverage_per_window`(4.3절): 두 창 결과의 `duration_seconds`·`covered_seconds`·`unclassified_seconds`, 각 결과 `==` 직접 자르고 당긴 구간의 `segment_coverage`, `window_coverages(f1_spans(), ()) == ()`.
  - 096 기존 테스트는 열어서 고치지 않는다. 기존 `failed_only_seconds` 기대값(S1~S6, 추가 두 케이스)이 그대로 통과해야 한다.
- 커밋: refactor(segment-audit): share failed-only intervals and window coverage as public helpers
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 092 측정·음량을 102 사실로 옮기고 뺄셈 잔차만 0으로 바꾼다
- 담당: Codex
- AC: AC-2, AC-3, AC-5
- 시작 조건: T1 커밋
- 테스트: unit — tests/test_segment_facts.py::test_f1_measurement_matches_the_102_hand_values, tests/test_segment_facts.py::test_loudness_keeps_its_signed_delta, tests/test_segment_facts.py::test_subtraction_residues_become_zero_only_inside_the_tolerance, tests/test_segment_facts.py::test_regression_residue_no_longer_fails_validation, tests/test_segment_facts.py::test_adapter_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/segment_facts.py, tests/segment_facts_fixtures.py, tests/test_segment_facts.py
- 메모:
  - contract 2절(`RESIDUE_TOLERANCE`, `_SUBTRACTED_FIELDS` 다섯 개·순서, 규칙 1~3)과 3.2절 `measurement_facts`·`loudness_facts`. `processed_unclassified_seconds`·`segment_facts`는 T3.
  - `test_f1_measurement_matches_the_102_hand_values`(4.5절): 102 `f1_measurement()`(import만)와 필드별 비교. 비트 동일을 요구하지 않는다(`out_of_range 5.600000000000001`, talk `p95 4.699999999999999`).
  - `test_loudness_keeps_its_signed_delta`(4.5절 네 입력).
  - `test_subtraction_residues_become_zero_only_inside_the_tolerance`(parametrize 다섯 필드 × 4.4절 값): `0.0`으로 바뀌는 값, 그대로인 값(`-0.0`·`0.0`·`1e-15`·`None`), `pytest.raises(ValidationError)` 값. `covered_seconds = -1e-9` → `ValidationError`.
  - `test_regression_residue_no_longer_fails_validation`(4.4절 끝): 092 원값 세 개 정확히, 원값 직접 검증 `ValidationError`, `coverage_facts` 결과의 `same_label_duplicate_seconds == 0.0`, 다른 필드 원값 그대로.
  - `test_adapter_imports_and_dependency_direction`(contract 1절): `ast`로 `segment_facts.py`의 import 모듈 집합이 목록 안, `src/setlister/tracking/**`·`src/setlister/segmentation/**`에 `setlister.pipeline` import 없음. `tests/test_architecture.py`는 고치지 않는다.
- 커밋: feat(segment-facts): adapt 092 coverage and loudness into 102 segment facts
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 실패 청크 시간과 처리된 미분류 시간을 계산해 SegmentFacts를 조립한다
- 담당: Codex
- AC: AC-4
- 시작 조건: T2 커밋
- 테스트: unit — tests/test_segment_facts.py::test_failed_and_processed_unclassified_match_the_hand_table, tests/test_segment_facts.py::test_missing_chunks_bounds_or_duration_leave_both_values_missing, tests/test_segment_facts.py::test_segment_facts_assembles_post_pre_and_loudness, tests/test_segment_facts.py::test_processed_unclassified_scales_with_failed_windows
- 수정 파일: src/setlister/pipeline/segment_facts.py, tests/segment_facts_fixtures.py, tests/test_segment_facts.py
- 메모:
  - contract 3.2절 `processed_unclassified_seconds`·`segment_facts`(092 post 호출 한 번, `failed_only_intervals`에 `coverage.duration_seconds`).
  - `test_failed_and_processed_unclassified_match_the_hand_table`(parametrize P1~P9·E1·E6): `segment_facts(post_merge=…, pre_merge=None, chunks=…, duration_seconds=…, loudness_length=None)`의 두 값, `processed >= 0.0`, `post_merge.coverage.unclassified_seconds`가 원래 미분류(1.5, E1 10.0)로 따로 남음.
  - `test_missing_chunks_bounds_or_duration_leave_both_values_missing`(parametrize E2~E5): 두 값 `is None`. E4·E5에서 `post_merge.coverage.duration_seconds is None`. `processed_unclassified_seconds(spans, coverage, None) is None`도 본다.
  - `test_segment_facts_assembles_post_pre_and_loudness`: F1·청크 done 0–15·done 12–25.4·D 25.4·음량 26, `pre_merge=f1_spans()` → `post_merge`·`pre_merge`가 `measurement_facts(f1_spans(), 25.4)`와 같음, `loudness == (26, 26, 0)`, failed `0.0`, processed 1.5(`approx`). `pre_merge=None` → `None`.
  - `test_processed_unclassified_scales_with_failed_windows`(4.6절): 값만 단언하고 시간은 재지 않는다.
- 커밋: feat(segment-facts): derive failed-chunk and processed-unclassified seconds from shared intervals
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 어댑터 사실이 102 빌더에서 LIVE_FULL과 같은 구간 지표를 만드는지 확인한다
- 담당: Codex
- AC: AC-6
- 시작 조건: T3 커밋
- 테스트: unit — tests/test_segment_facts_payload.py::test_adapter_facts_reproduce_the_live_full_segment_metrics, tests/test_segment_facts_payload.py::test_regression_residue_records_a_zero_duplicate_metric
- 수정 파일: tests/segment_facts_fixtures.py, tests/test_segment_facts_payload.py
- 메모:
  - 확인 테스트다. **제품 코드를 바꾸지 않는다**. 실패하면 고치지 말고 멈추고 보고한다. RED 대신 반례 재현을 보고한다:
    작업 사본에서 `coverage_facts`의 정규화를 잠시 끄면 두 번째 테스트가 `ValidationError`로 실패함을 확인하고 되돌린다(커밋하지 않음).
    설계 시 probe(제품 미수정)로 두 테스트의 기대값을 확인했다: LIVE_FULL `seg_`·`pre_seg_` 지표 최대 차이 1.8e-15·결측 동일, 회귀 입력 결측은 위 두 개뿐.
  - `test_adapter_facts_reproduce_the_live_full_segment_metrics`: 102 `live_full_facts()`의 `segments`를 T3 조립 입력(F1·done 0–15·done 12–25.4·D 25.4·음량 26·`pre_merge=f1_spans()`)으로 바꾼 사실과 원래 사실을 각각 `build_run_payload`.
    `seg_`·`pre_seg_`로 시작하는 지표 키 집합이 같고 값이 `abs 1e-9, rel 0`으로 같으며, `missing`이 같다(LIVE_FULL은 `chunks.retries` 하나).
  - `test_regression_residue_records_a_zero_duplicate_metric`: `live_full_facts().model_copy(update={"duration_seconds": 17.8, "loudness_values": 18, "segments": segment_facts(post_merge=regression_spans(), pre_merge=regression_spans(), chunks=(done 0–17.8,), duration_seconds=17.8, loudness_length=18)})` →
    `seg_dup_same_s == 0.0`, `pre_seg_dup_same_s == 0.0`, `seg.`로 시작하는 결측이 정확히 `{"seg.len.singing": "no_values", "seg.len.humming": "no_values"}`(`inconsistent` 없음).
- 커밋: test(segment-facts): confirm adapter facts through the 102 run payload builder
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
