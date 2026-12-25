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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`a6e51bd`. Claude 독립 검토 통과(조건 없음): `tests/test_segment_audit_intervals.py`와 096 `test_segment_audit_report.py`·`_rows.py`·`_cli.py`·`_readonly.py` 92 passed(`--no-cov`), 변경 파일 3개(태스크 표와 같음), 096 테스트 네 파일·`segmentation/`·`tracking/`·앱 파일은 `8d9e50c..HEAD` 무변경, 추가 줄에 `Any`·`# type: ignore`·`sleep` 없음, 트레일러 `Task: 108-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range b7b910d..a6e51bd` rc=0. RED(공개 함수 없음 `AttributeError` 21 failed) → GREEN 92 passed와 전체 VERIFY 2020 passed(1999 + 새 21건)·100%(TOTAL 6793문·1536분기, `segment_audit.py` 333문·84분기 100%), 커밋 훅 다섯 개 통과는 Codex 보고(`.agent-reports/108-T1.md`·`108-T1-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `failed_only_intervals`는 계약 3.1절 규칙 순서 그대로다 — `D is None`·빈 청크·시각 `None` 하나라도 → `None`(D 재검증 없음), `(max(s, 0.0), min(e, D))` 자름, `FAILED`·`DONE`만 쓰고 다른 상태 무시, 기존 `_merged_intervals`로 각각 합침, 두 포인터 뺄셈(완료 구간이 다음 실패에 걸치면 `i`를 유지), 끝점은 잘린 청크 끝점 그대로. 손계산 표 P1~P9·E1·E6과 `split`(순서가 섞인 실패 둘에 걸친 완료)이 구간·합 모두 맞고, 빈 결과는 `()`·`0.0`, 결측 E2~E5는 `None`(결측 대 빈 결과 구분 유지). `_chunk_evidence`는 겹침 창·`overlap_seconds`·`None` 조건을 그대로 두고 `failed_only_seconds`만 공개 함수로 계산한다(096 `None` 조건과 새 함수 `None` 조건이 같은 입력 집합). `_overlap_attribution`의 inside·outside 계산은 그대로다. CLI·DB 읽기·`ChunkEvidence`·`REPORT_SCHEMA`·`missing` 코드는 diff 밖이다.
    탐침(제품 미수정, 저장소 밖 임시 파일, 합성 입력만): (1) 무작위 3만 입력(청크 1~8개, 0 앞·D 뒤·길이 0·음수 길이·소수 첫째 자리 맞닿음 포함, 상태 failed·done·pending)에서 결과 구간이 `Fraction` 중점 무차별 계산과 **끝점까지 정확히 같고**, 서로소·시작 순·맞닿지 않음·`[0, D]` 안. `8d9e50c`의 `_failed_only_seconds`와 초 값 차이 최대 `3.6e-15`. (2) 무작위 3천 `SourceRows`(D `None`·0·−1·`nan`·유효, 청크 0~5개·시각 결측, 구간 0~6개)에서 `8d9e50c` `audit_source`와 새 `audit_source`의 JSON이 `failed_only_seconds`를 빼고 정확히 같고, 그 값은 `None` 위치가 같고 `abs 1e-9` 안.
  - 사소한 점(수용): 손계산 표 테스트는 `previous_end <= start`로 맞닿음까지 허용해 계약의 "서로소"보다 약하게 본다. 실패 합집합이 맞닿지 않게 합쳐지고 조각 사이에는 길이 양수인 완료 구간이 있어 맞닿음은 생기지 않으며, 탐침 (1)이 엄격 부등호로 확인했다. `failed_only_seconds`에 docstring이 없다(한 줄 함수).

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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`d8e6ffa`. Claude 독립 검토 통과(조건 없음): `tests/test_segment_facts.py`·`test_segment_audit_intervals.py`·102 `test_tracking_payload*`·096 `test_segment_audit_*` 네 파일 297 passed(`--no-cov`), 변경 파일 3개(태스크 표와 같음), `segmentation/`·`tracking/`·096 테스트 네 파일·102·096 도우미·`test_architecture.py`·`conftest.py`·`docs/`·`api/`는 `8d9e50c..HEAD` 무변경, 추가 줄에 `Any`·`# type: ignore`·`sleep` 없음, 트레일러 `Task: 108-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range 2e04c23..d8e6ffa` rc=0. RED(`segment_facts` 모듈 없음 `ImportError`) → GREEN 60 passed와 전체 VERIFY 2080 passed(2020 + 새 60건)·100%(TOTAL 6812문·1540분기, `segment_facts.py` 19문·4분기 100%), 커밋 훅 다섯 개 통과는 Codex 보고(`.agent-reports/108-T2.md`·`108-T2-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `coverage_facts`는 계약 2절 규칙 1~3 그대로다 — `model_dump(mode="json")`, `_SUBTRACTED_FIELDS` 다섯 개·순서만 `float`·`isfinite`·`-1e-6 <= v < 0`이면 `0.0`, `CoverageFacts.model_validate`로 엄격 검증하고 예외를 잡지 않는다. 102 `_TOLERANCE`를 import하지 않는다. `measurement_facts`·`loudness_facts`는 3.2절과 같고(키 `str(label)`, 음량 `delta` 부호 유지), `processed_unclassified_seconds`·`segment_facts`는 아직 없다(T3).
    테스트는 4.4절 값 전부(다섯 필드 × 11값 + `covered_seconds -1e-9`), `-0.0`·`0.0` 부호를 `copysign`으로, 회귀 원값 세 개 정확히·원값 직접 검증 `ValidationError`·나머지 필드 원값과 정확히 같음, F1 대조 `abs 1e-9, rel 0`·`count`·`short_count` 정확, 음량 네 입력, `ast` 의존 방향(절대·상대 import 모두)을 본다.
    탐침(제품 미수정, 저장소 밖 임시 파일, 합성 입력만): (1) `model_dump(mode="json")`이 `nan`·`±inf`·`-0.0`을 float 그대로 두어 `None`으로 숨기지 않는다. (2) 대상 밖 다섯 필드(`duration_seconds`·`raw_seconds`·`clipped_seconds`·`covered_seconds`·`multi_label_seconds`)와 `labels.*`의 `-1e-12`·`-1e-6`·`nan`·`±inf`는 모두 `ValidationError`. (3) 대상 다섯 필드에서 `nextafter(-1e-6, -inf)` → `ValidationError`, `-5e-7`·`-5e-324` → `+0.0`, `-0.0` 부호 유지. (4) 무작위 2만 092 입력(D `None`·0·−1·`nan`·`inf`·유효, 구간 0~7개)에서 `measurement_facts` 실패 0건, 바뀐 값 32개는 모두 대상 필드의 `[-1e-6, 0)` → `0.0`, 그 밖 필드와 `span_statistics`는 092 원값과 정확히 같다.
  - 사소한 점(수용): 어댑터 import 검사는 계약 1절 목록의 부분집합(`<=`)으로 본다 — T2 시점에는 `setlister.pipeline.segment_audit`·`fsum`을 아직 쓰지 않기 때문이다. T3이 그 import를 더한 뒤에도 같은 검사로 충분하다. `measurement_facts`·`loudness_facts`에 docstring이 없다.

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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`8f03301`. Claude 독립 검토 통과(조건 없음): `tests/test_segment_facts.py`·`test_segment_audit_intervals.py`·102 `test_tracking_payload*`·096 `test_segment_audit_*` 네 파일 319 passed(`--no-cov`), 변경 파일 3개(태스크 표와 같음), `segmentation/`·`tracking/`·096 테스트 네 파일·102·096 도우미·`test_architecture.py`·`conftest.py`·`docs/`·앱 파일은 `8d9e50c..HEAD` 무변경, 추가 줄에 `Any`·`# type: ignore`·`sleep` 없음, 트레일러 `Task: 108-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range 3177f3d..8f03301` rc=0. RED(`segment_facts` 속성 없음 `AttributeError` 22 failed) → GREEN 22 passed와 전체 VERIFY 2102 passed(2080 + 새 22건)·100%(TOTAL 6824문·1542분기, `segment_facts.py` 31문·6분기 100%), 커밋 훅 다섯 개 통과는 Codex 보고(`.agent-reports/108-T3.md`·`108-T3-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `processed_unclassified_seconds`는 계약 3.2절 그대로다 — `failed_only is None`·`coverage.unclassified_seconds is None` → `None`, 아니면 `max(0.0, unclassified − fsum(window_coverages(spans, F)의 unclassified or 0.0))`, `coverage`를 바꾸지 않는다. `segment_facts`는 순서 1~3 그대로 `segment_coverage(post_merge, D)` 한 번 → `failed_only_intervals(chunks, coverage.duration_seconds)`(검증된 D) → 비공개 `_measurement(post_merge, coverage)`로 post 측정(092 재호출 없음, `measurement_facts`도 같은 도우미를 써 규칙 하나), pre는 `measurement_facts(pre_merge, duration_seconds)`·`None` 유지, 음량은 원래 D로 `loudness_facts`, 실패 시간 `None`/`failed_only_seconds`. 예외를 잡지 않는다. import는 계약 1절 목록과 같다(T2의 `<=` 검사가 그대로 통과).
    테스트는 손계산 표 P1~P9·E1·E6(두 값 `abs 1e-9`, `processed >= 0`, 원래 미분류 1.5·E1 10.0 보존), 결측 E2·E3 시작/끝·E4·E5 네 D(두 값 `None`, E4·E5 `duration_seconds is None`, `processed_unclassified_seconds(…, None)`·D 무효 시 `()`도 `None`), 조립(post·pre 동일·`pre_merge=None`·음량 `(26, 26, 0)`·failed 0·processed 1.5), 4.6절 규모(21600·21600·10800, `abs 1e-6`, 시간 단언 없음)를 본다.
    탐침(제품 미수정, 저장소 밖 임시 파일, 합성 입력만): (1) 무작위 2만 입력(D 0.1~12.0, 구간 0~7개, 청크 1~7개·0 앞·D 뒤·길이 0, 상태 failed·done·pending)에서 `failed_chunk_seconds`·`processed_unclassified_seconds`가 0.1초 격자 무차별 계산(미분류이면서 F 밖인 시간)과 `abs 1e-9`로 모두 일치, 음수 0건, `post_merge`·`pre_merge`가 `measurement_facts`와 같음. (2) `segment_coverage` 호출 수가 post만 1회, post+pre 2회.
  - 사소한 점(수용): `processed_unclassified_seconds`에 docstring이 없다. 규모 입력을 `scale_inputs()` 도우미로, 조립 청크를 `OVERLAPPING_DONE` 상수로 둔 것은 도우미 파일 규칙(공통 입력은 도우미에서만)과 맞다.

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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`b3f2c65`. Claude 독립 검토 통과(조건 없음): `tests/test_segment_facts_payload.py`·`test_segment_facts.py`·102 `test_tracking_payload.py` 226 passed(`--no-cov`), 변경 파일 2개(태스크 표와 같음, 테스트만), `src/`는 `8f03301..b3f2c65` 무변경이고 `segmentation/`·`tracking/`·102 도우미·`test_architecture.py`·`conftest.py`·`docs/`·앱 파일은 `8d9e50c..HEAD` 무변경, 추가 줄에 `Any`·`# type: ignore`·`sleep` 없음, 트레일러 `Task: 108-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range ba8d06c..b3f2c65` rc=0. 확인 테스트라 RED 대신 반례(작업 사본 밖 임시 복사본에서 정규화 대입을 `pass`로 바꿔 두 번째 테스트가 `same_label_duplicate_seconds = -3.552713678800501e-15` `ValidationError`로 실패)와 GREEN 2 passed, 전체 VERIFY 2104 passed(2102 + 새 2건)·100%(TOTAL 6824문·1542분기), 커밋 훅 다섯 개 통과는 Codex 보고(`.agent-reports/108-T4.md`·`108-T4-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 첫 테스트는 `live_full_facts()`의 `segments`만 T3 조립 입력(F1·done 0–15·done 12–25.4·D 25.4·음량 26·`pre_merge=f1_spans()`)으로 바꿔 두 `build_run_payload`의 `seg_`·`pre_seg_` 키 집합 `==`, 값 `approx(abs=1e-9, rel=0)`, `missing`이 둘 다 정확히 `{"chunks.retries": "not_measured"}`인지 본다. 두 번째 테스트는 회귀 입력(post·pre 모두 `regression_spans()`, done 0–17.8, D 17.8, 음량 18)으로 `seg_dup_same_s`·`pre_seg_dup_same_s` `== 0.0`, `seg.` 결측이 정확히 singing·humming `no_values` 둘(`inconsistent` 없음)인지 본다 — 정정된 AC-6(`2859b41`)과 같다. 새 도우미는 `REGRESSION_DONE` 하나(공통 입력은 도우미에서만).
    탐침(제품 미수정, 저장소 밖 임시 스크립트, 합성 입력만): (1) LIVE_FULL 구간 지표 85개(`seg_` 50·`pre_seg_` 35) 키 집합 동일, 최대 차이 `1.78e-15`, 구간 밖 지표도 정확히 같음. (2) `pre_merge=None`이면 키 집합이 달라지고 `seg.pre_merge` `not_measured`가 생겨 첫 테스트가 pre 대조를 실제로 검사함. (3) 회귀 입력 전체 결측은 `chunks.retries`·`seg.len.humming`·`seg.len.singing` 셋. (4) 같은 프로세스에서 `RESIDUE_TOLERANCE = 0.0`으로 정규화를 끄면 회귀 입력이 `same_label_duplicate_seconds` `-3.552713678800501e-15` `ValidationError`, 되돌리면 `0.0` — Codex 반례와 같은 값.
  - 사소한 점(수용): `_segment_metrics`의 반환 주석이 `dict[str, float]`로 102 지표 값 타입에 맞고, 첫 테스트가 `missing`을 `MissingReason`(str enum)과 문자열로 비교하는 것은 102 기존 테스트와 같은 방식이다.
