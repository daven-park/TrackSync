---
id: "108"
title: 구간 집계 사실 어댑터 (092·096 → 102 SegmentFacts, 실패 청크·처리된 미분류 시간)
status: Done           # 2026-12-23 spec-verify 통과 (b7b910d..d2c0e46). 기록 활성화·Z2는 범위 밖
milestone: Post-MVP
domains: [SEG, ING]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "092", "096", "102"]
---

# 108 구간 집계 사실 어댑터 (Z4-D)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `8d9e50c`(A+D 병합: 092·096이 102·106 위에 들어옴. 총괄 게이트 1999 passed·커버리지 100%).
> 102 spec·contract 10절 "후속 연동" **Z4-D**를 이 스펙으로 확정한다.
> 정의 출처: 089 contract 9절(`seg_failed_chunk_s`·`seg_processed_unclassified_s`), 092 contract 1~4절(`segment_coverage`·`span_statistics`·`loudness_alignment`, F1),
> 096 contract 3절(`failed_only_seconds`, 겹침 창의 창별 `segment_coverage`), 102 contract 3·6·9·10절(사실 모델·구간 지표·F1 손계산값·Z4-D 규칙).
> 총괄 결정 D1~D3(2026-12-23, 아래 "결정 기록")이 102 contract 10절 한 줄 규칙과 096 contract 3절에 붙는 공개 함수를 정한다.
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`는 바꾸지 않았다. 바꾼 선행 문서는 102 contract 10절 Z4-D 행과 096 contract 3절뿐이다.

## 배경

102는 구간 집계를 **092 필드 이름 그대로의 사실 모델**(`CoverageFacts`·`SpanStatsFacts`·`LoudnessFacts`·`SegmentMeasurement`·`SegmentFacts`)로 받고,
092 함수를 부르는 일은 D가 통합된 뒤 Z4-D로 미뤘다. A+D 병합(`8d9e50c`)으로 092·096 코드가 같은 브랜치에 들어왔다. 병합 직후 독립 대조(읽기 전용 probe) 결과는 다음과 같다.

1. **이름·모양은 맞는다.** 092 `SegmentCoverage`·`LabelSpanStats`·`LoudnessAlignment`의 `model_dump(mode="json")`이 102 사실 모델에 그대로 들어간다. 라벨 키 4개도 같다.
2. **F1 값은 맞지만 비트까지 같지는 않다.** 092 F1 결과와 102 `f1_measurement()` 손계산값이 `abs 1e-9` 안에서 같다(`out_of_range 5.600000000000001` 대 `5.6`, talk `p95 4.699999999999999` 대 `4.7`).
3. **음수 잔차.** 092는 뺄셈으로 만든 값(`same_label_duplicate_seconds` 등)에 `-3.552713678800501e-15` 같은 잔차를 낼 수 있다(예: bgm 1.3–10.9, talk 3.5–6.8, D 17.8. 무작위 2만 입력 중 약 0.24%).
   102 `NonNegativeFloat`가 이를 `ValidationError`로 거절하고, 102 규칙상 Z2는 그 Run 기록 전체를 건너뛴다.
4. **실패 청크 시간을 다시 쓸 공개 경로가 없다.** 096 `failed_only_seconds`는 `pipeline/segment_audit.py`의 비공개 `_failed_only_seconds`에만 있고, 공개 경로는 DB 행 모양 `audit_source(SourceRows)`뿐이다.
5. **처리된 미분류 시간은 구현이 없다.** 089 9절 정의의 "실패 범위"가 실패 합집합인지 실패 − 완료인지 모호하다.

clamp 뒤에는 무작위 2만 입력 모두 102 교차 검사(`_measurement_metrics`)를 통과했고(`inconsistent` 0), 096 failed-only 값은 음수가 0건이었다.

## 범위와 완료 조건

T1~T4로 끝난다. 바꾸는 제품 파일은 `src/setlister/pipeline/segment_audit.py`(096 공개 함수 3개 추가, 비공개 계산을 그 함수로 대체)와
새 모듈 `src/setlister/pipeline/segment_facts.py`(어댑터) 두 개다. 테스트는 새 파일 `tests/segment_facts_fixtures.py`(도우미)·`tests/test_segment_audit_intervals.py`·`tests/test_segment_facts.py`·`tests/test_segment_facts_payload.py`(모두 unit)다.
합성 구간·청크 입력만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하고, 096 기존 테스트가 **고치지 않고** 그대로 통과하는 것이 완료 조건이다.

바꾸지 않는 것: 092 `segmentation/coverage.py`·`spans.py`, 102 `tracking/payload.py`(사실 모델·빌더·허용 오차), 그 밖의 `tracking/*`, 096 CLI·DB 읽기·리포트 스키마(`096.1`)·`SourceRows`·`ChunkRow`·`audit_source` 시그니처,
앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`), 기존 테스트·도우미(`tests/tracking_payload_fixtures.py`·`tests/segment_audit_fixture.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`,
의존성·락파일·`docs/`·`specs/README.md`.

**108은 기록을 켜지 않는다.** 어댑터를 부르는 곳(Z2-Pipeline의 ORM → 사실 변환·종료 기록)이 없고, 101 G-Z5도 그대로다.

## 사용자 스토리

- 운영자로서 MLflow Run의 구간 집계가 092 리포트·096 감사와 **같은 계산**에서 나오길 원한다. 같은 영상을 두 경로로 보면 같은 숫자여야 한다.
- 운영자로서 부동소수 잔차 하나 때문에 Run 기록 전체가 사라지지 않길 원한다. 그러나 진짜 음수·NaN 같은 버그는 숨겨지지 않고 드러나길 원한다.
- 운영자로서 미분류 시간 중 **청크 실패로 아예 분석되지 않은 시간**과 **분석했는데 아무 라벨도 없었던 시간**을 나눠 보길 원한다. 원래 미분류 시간도 그대로 남아야 한다.

## 요구사항

- R1 (FR-15). 어댑터는 092 `segment_coverage`·`span_statistics`·`loudness_alignment`의 결과를 `model_dump(mode="json")` → 102 사실 모델로 옮긴다. 구간 집계를 다시 계산하지 않는다.
- R2 (NFR-04, D1). 092 `SegmentCoverage`의 **뺄셈으로 만든 다섯 필드**(`out_of_range_seconds`·`unclassified_seconds`·`same_label_duplicate_seconds`·`cross_label_duplicate_seconds`·`duplicate_excess_seconds`)만,
  값이 유한하고 `-1e-6 <= v < 0`이면 `0.0`으로 바꾼 뒤 102 모델로 엄격하게 검증한다. 양수·`0.0`·`None`·다른 필드·`span_statistics`·음량(부호 있는 `delta`)은 바꾸지 않는다.
  `-1e-6`보다 작은 음수와 비유한 값은 바꾸지 않아 102 검증이 `ValidationError`를 낸다.
- R3 (D2). 096의 실패 전용 구간 계산을 공개 함수 `failed_only_intervals`·`failed_only_seconds`로, 창별 `segment_coverage`를 `window_coverages`로 `pipeline/segment_audit.py`에 둔다.
  096 `audit_source`와 108 어댑터가 **같은 구현**을 쓴다. 096 CLI·DB 의미(청크 시각 결측 → None, D 무효 → None, `[0, D)` 자름, `failed`·`done` 외 상태 무시)는 바뀌지 않는다.
- R4 (D3, 089 9절). `failed_chunk_seconds` = |F|, F = (실패 청크 범위 합집합 − 완료 청크 범위 합집합) ∩ `[0, D)`(서로소 구간들).
  `processed_unclassified_seconds` = `max(0, unclassified − Σ_i unclassified(F_i))`, 여기서 `unclassified(F_i)`는 F_i로 자르고 당긴 구간으로 092 `segment_coverage`를 부른 값이다. 원래 `unclassified_seconds`는 그대로 따로 남는다.
- R5. 청크가 없거나, 시각이 없는 청크가 하나라도 있거나, D가 없거나 무효(`None`·0 이하·비유한)면 `failed_chunk_seconds`·`processed_unclassified_seconds`는 `None`이다(102 결측 규칙으로 간다).
  청크는 있지만 실패 전용 구간이 비었으면 `failed_chunk_seconds = 0.0`, `processed_unclassified_seconds = unclassified`다.
- R6. 계산 비용: 청크 n개는 정렬 한 번과 선형 훑기(O(n log n)), 처리된 미분류는 F 구간마다 092를 한 번(O(|F|·m log m), m = 구간 수). 실패 청크 수에 비례하며 모든 청크 쌍을 돌지 않는다.
- R7. 의존 방향: `setlister.pipeline` → `setlister.tracking.payload`·`setlister.segmentation`만. `setlister.tracking`·`setlister.segmentation`은 `setlister.pipeline`을 import하지 않는다.

## 수용 기준

- AC-1 (R3). `failed_only_intervals`가 겹침·맞닿음·자름·다른 상태·시각 결측·청크 없음·D 없음 입력에서 계약 4절 표의 구간을 돌려주고, `failed_only_seconds`가 그 길이 합이다. `window_coverages`가 창별 092 결과와 같다.
  096 기존 테스트(`tests/test_segment_audit_*.py`)가 고치지 않고 통과하고, `_failed_only_seconds`는 없어진다.
- AC-2 (R1, R2). F1 구간(D 25.4)의 `measurement_facts`가 102 `f1_measurement()`와 모든 수에서 `abs 1e-9, rel 0`으로 같고 정수·`None`은 정확히 같다. `loudness_facts(26, 25.4)`가 `(26, 26, 0)`, `(25, 25.4)`가 delta `-1`.
- AC-3 (R2). 회귀 입력(bgm 1.3–10.9, talk 3.5–6.8, D 17.8)에서 092 원값은 음수이고 102 모델은 원값을 거절하며, `coverage_facts`는 `0.0`을 낸다. 경계 `-1e-6` → `0.0`, `-1.0000001e-6`·`nan`·`-inf`·`inf` → `ValidationError`, 양수 `1e-15`·`None`은 그대로.
- AC-4 (R4, R5). 계약 4절 P1~P7·E1~E6 입력에서 `segment_facts`의 `failed_chunk_seconds`·`processed_unclassified_seconds`가 손계산값과 `abs 1e-9`로 같고, 결측 입력은 `None`, 결과는 항상 0 이상이다.
- AC-5 (R7). `segment_facts.py`의 import가 계약 1절 목록과 같고, `src/setlister/tracking`·`src/setlister/segmentation` 어느 파일도 `setlister.pipeline`을 import하지 않는다(`ast`).
- AC-6 (확인). 어댑터 사실을 102 `live_full_facts()`에 넣은 `build_run_payload` 결과의 `seg_*`·`pre_seg_*` 지표와 결측이 원래 LIVE_FULL과 같다(`abs 1e-9`). 회귀 입력(구간이 bgm·talk뿐)을 넣으면 `seg.`로 시작하는 결측이 정확히 `{"seg.len.singing": "no_values", "seg.len.humming": "no_values"}`(빈 라벨에 대한 102 기존 의미, `inconsistent` 없음)이고 `seg_dup_same_s == 0.0`·`pre_seg_dup_same_s == 0.0`이다.

## 범위 밖

- Z2-Pipeline: ORM 행 → `SegmentSpan`·`ChunkRow` 변환, `finalize_source`의 병합 전 측정, 종료 기록 호출, 재조정. 108 어댑터를 부르는 코드는 만들지 않는다.
- Z4-E(인식), Z5 히스토그램 연결(092 `score_histogram`), Backfill CLI, Dev·실제 DB·MLflow.
- 092·102 모델·허용 오차·결측 규칙 변경. 096 리포트에 처리된 미분류 시간 추가.

## 결정 기록

- 2026-12-23 독립 대조(`8d9e50c`, 읽기 전용 probe, 산출물 없음): "배경" 1~5. 무작위 2만 입력 중 47건이 음수 잔차로 102 검증 실패(`same_label_duplicate_seconds`·`cross_label_duplicate_seconds`·`duplicate_excess_seconds`).
  clamp 뒤 `_measurement_metrics` `inconsistent` 0건, 096 failed-only 음수 0건. 이 대조에서 설계를 멈추고 총괄에 D1~D3를 올렸다.
- 2026-12-23 총괄 결정 **D1**: 어댑터에서만 정규화한다. 092가 만든 0 이상이어야 하는 파생 초 값의 뺄셈 잔차 `[-1e-6, 0)`을 `0.0`으로 바꾼 뒤 102로 엄격 검증한다.
  092·102 모델, 양수, 결측(`None`), 부호 있는 측정(음량 `delta`)은 바꾸지 않는다. 더 큰 음수·비유한 값은 가리지 않는다. 경계·구체 회귀·F1 대조(`abs 1e-9, rel 0`)를 테스트한다.
  → 대상은 092 정의에서 뺄셈으로 만든 다섯 필드다(계약 2절). 나머지 필드는 양수 폭의 `fsum`이라 음수가 될 수 없어 대상에서 뺀다.
- 2026-12-23 총괄 결정 **D2**: 어댑터는 `pipeline` 패키지에 두고, `pipeline/segment_audit.py`에 공개 `failed_only_intervals`·`failed_only_seconds`를 최소 API로 둬 096과 구현을 함께 쓴다. 역의존 없음.
  CLI·DB 의미, 청크 시각 결측, D 자름, 상태 처리를 보존하고 구간 계산을 중복하지 않는다.
  → 같은 이유로 096 `_overlap_attribution`의 "창으로 자르고 당겨 092 부르기"도 공개 `window_coverages`로 뽑아 D3와 함께 쓴다(중복 회피를 위한 세 번째 공개 함수, 096 계약 3절에 기록).
- 2026-12-23 총괄 결정 **D3**: F = (실패 합집합 − 완료 합집합) ∩ `[0, D)`(089 인접 정의·096과 같음). 구간을 F 구간마다 자르고 당겨 092를 다시 쓰고, 덮이지 않은 F만 전체 미분류에서 빼고 0에서 자르며, 원래 미분류는 따로 보존한다.
  손계산 예(부분 겹침 실패/완료, 덮인 구간), 결측 대 빈 입력, D 경계, 쓸 만한 계산 비용을 넣는다. → 계약 4절 P1~P7·E1~E6, R6.
- 2026-12-23 설계: 102 `SegmentFacts`의 주석("096 failed_only_seconds 정의", "089 9절 정의")과 필드는 그대로다. 102 contract 10절 Z4-D 행만 위 결정으로 고친다(102 spec "후속 연동" 표는 이력으로 남긴다).
- 2026-12-23 설계: `failed_only_intervals`는 D를 스스로 검증하지 않는다. 호출자는 092 `segment_coverage(...).duration_seconds`(이미 검증된 D 또는 `None`)를 넘긴다 — 096 `audit_source`가 이미 이렇게 하고, D 검증 규칙을 두 번 쓰지 않기 위해서다.
- 2026-12-23 T1 검토: 096 공유 구간 함수(`a6e51bd`)가 AC-1과 계약 3.1·5절과 같다(규칙 1~5 순서, 잘린 끝점 그대로·정렬 + 선형 두 포인터·`product` 없음, `window_coverages`는 096 창별 계산을 그대로 옮김 — 총괄이 세 번째 공개 함수로 승인, `_failed_only_seconds` 삭제, 096 테스트 네 파일 무수정 통과). 합성 탐침(무작위 3만 청크 입력 구간 정확 일치, `audit_source` 3천 건 리포트 동일) 통과. 문서 정정 없음. T2를 시작해도 된다.
- 2026-12-23 T2 검토: 092 → 102 어댑터(`d8e6ffa`)가 AC-2·AC-3·AC-5와 계약 2절·3.2절과 같다(뺄셈 다섯 필드만 유한 `[-1e-6, 0)` → `0.0`, 그 밖은 엄격 거절, F1 `abs 1e-9` 대조, 회귀 잔차 0.0·나머지 원값 그대로, 음량 부호 유지, 역의존 없음). 합성 탐침(경계·대상 밖 필드 거절·무작위 2만 입력 실패 0건) 통과. 문서 정정 없음. T3를 시작해도 된다.
- 2026-12-23 T3 검토: 실패 청크·처리된 미분류 시간과 `SegmentFacts` 조립(`8f03301`)이 AC-4와 계약 3.2·4.1·4.2·4.6절과 같다(F = 096 공유 `failed_only_intervals`, 덮이지 않은 F만 빼고 0에서 자름, 원래 미분류 보존, 결측 `None` 대 빈 `()`·`0.0` 구분, post 092 한 번 호출). 합성 탐침(무작위 2만 입력 0.1초 격자 무차별 계산 일치·음수 0건) 통과. 문서 정정 없음. T4를 시작해도 된다.
- 2026-12-23 T4 착수 전 정정(총괄 확인, `ba8d06c`): AC-6의 "회귀 입력을 넣으면 `seg.*` 결측이 없고"는 102 `payload.py`(빈 라벨 `count == 0` → `seg.len.<label>` `no_values`, 702–705행)와 T4 메모(결측이 정확히 singing·humming `no_values` 둘)에 어긋났다. 회귀 입력은 bgm·talk만 있어 singing·humming 결측은 102 기존 의미대로 나와야 한다.
  102 의미와 T4 요구를 그대로 두고 AC-6만 T4 메모와 같게 고쳤다(정확히 그 두 `no_values`, `inconsistent` 없음, `seg_dup_same_s`·`pre_seg_dup_same_s` 모두 `0.0`). LIVE_FULL 대조 문장은 그대로다. 108 계약·태스크에 같은 모순 문구는 없었다. 제품·테스트 변경 없음. T4를 다시 시작해도 된다.
- 2026-12-23 T4 검토: 102 빌더 확인 테스트(`b3f2c65`, 테스트만)가 AC-6과 같다(LIVE_FULL `seg_`·`pre_seg_` 키 집합·값 `abs 1e-9`·결측 `chunks.retries` 하나 동일, 회귀 입력 `seg_dup_same_s`·`pre_seg_dup_same_s` `0.0`·`seg.` 결측 singing·humming `no_values` 둘). 정규화를 끈 반례가 `ValidationError`로 실패함을 Codex 임시 복사본과 검토 탐침 양쪽에서 확인했다. 제품·문서 정정 없음. T1~T4 완료, spec-verify를 시작해도 된다.

## 검증 기록

- 2026-12-23 spec-verify (Claude, 통합 브랜치 `integration/backend-tracking`, 독점 계산 슬롯).
  커밋 범위 `b7b910d..d2c0e46`(첫 구현 `a6e51bd`의 부모 = 108 설계 커밋). 합성 입력만, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, `.venv/Scripts` PATH 앞. 설치·네트워크·`.env`·`data/`·Dev·포트·e2e 없음.
- 백엔드 VERIFY(공통 순서): `ruff check .` All checks passed · `ruff format --check .` 767 files already formatted · `mypy` Success: no issues found in 107 source files ·
  `pytest -q` **2104 passed, 8 deselected**(108.83s), TOTAL 6824문·1542분기 0 누락, `Required test coverage of 100% reached`. 프론트엔드는 이 스펙이 건드리지 않아 실행하지 않았다. e2e는 과제 조건상 실행하지 않았다(108은 unit만, UI·API·DB 변경 없음).
- 108 테스트 세 파일 `--no-cov -v` 105 passed(실패 0), 096 `test_segment_audit_report`·`_rows`·`_cli`·`_readonly` + 102 `test_tracking_payload*` `--no-cov` 216 passed(무수정 회귀).

| AC | 테스트 (실행 확인, `-v`) | 결과 |
|---|---|---|
| AC-1 | `test_segment_audit_intervals.py::test_failed_only_intervals_match_the_hand_table`(12) · `::test_failed_only_intervals_are_missing_without_chunks_bounds_or_duration`(8) · `::test_window_coverages_reuse_segment_coverage_per_window` + 096 네 파일 무수정 통과, `_failed_only_seconds`·`product` 없음(grep) | 통과 |
| AC-2 | `test_segment_facts.py::test_f1_measurement_matches_the_102_hand_values` · `::test_loudness_keeps_its_signed_delta` | 통과 |
| AC-3 | `test_segment_facts.py::test_subtraction_residues_become_zero_only_inside_the_tolerance`(56) · `::test_regression_residue_no_longer_fails_validation` | 통과 |
| AC-4 | `test_segment_facts.py::test_failed_and_processed_unclassified_match_the_hand_table`(11) · `::test_missing_chunks_bounds_or_duration_leave_both_values_missing`(8) · `::test_segment_facts_assembles_post_pre_and_loudness`(2) · `::test_processed_unclassified_scales_with_failed_windows` | 통과 |
| AC-5 | `test_segment_facts.py::test_adapter_imports_and_dependency_direction` + grep: `tracking/`·`segmentation/`에 `setlister.pipeline` import 0건 | 통과 |
| AC-6 | `test_segment_facts_payload.py::test_adapter_facts_reproduce_the_live_full_segment_metrics` · `::test_regression_residue_records_a_zero_duplicate_metric` | 통과 |

- 계약 대조: `segment_facts.py` import가 계약 1절 목록과 정확히 같다(`collections.abc.Sequence`, `math.fsum·isfinite`, `segment_audit` 네 이름, `segmentation.coverage` 네 이름, `spans.SegmentSpan`, `tracking.payload` 다섯 모델). `RESIDUE_TOLERANCE = 1e-6`·`_SUBTRACTED_FIELDS` 다섯 개·순서가 2절과 같고,
  공개 함수 `coverage_facts`·`measurement_facts`·`loudness_facts`·`processed_unclassified_seconds`·`segment_facts`와 `segment_audit.failed_only_intervals`·`failed_only_seconds`·`window_coverages`가 3절 시그니처대로 있다.
  `8d9e50c..HEAD`에서 `segmentation/`·`tracking/`·`api/`·`db/`·`pipeline.py`·096 테스트 네 파일·102·096 도우미·`test_architecture.py`·`conftest.py`·`docs/`·`specs/README.md`·`pyproject.toml`·`uv.lock` 변경 0건. 제품·테스트 diff는 태스크 표의 6개 파일뿐이다.
  추가 줄에 `Any`·`# type: ignore`·`sleep` 없음, 새 pydantic 모델·Protocol 없음.
- 096·102 호환: 096 `audit_source`가 공유 함수를 쓰고 기존 테스트가 무수정 통과(T1 탐침: 리포트 JSON 동일, `failed_only_seconds` `abs 1e-9`). 102 결측 의미는 그대로(AC-6 LIVE_FULL `missing` 동일, 회귀 입력 `seg.len.singing`·`seg.len.humming` `no_values`만, `inconsistent` 없음). 허용 오차는 어댑터 `[-1e-6, 0)` 다섯 필드만, 102 `_TOLERANCE` 미사용.
- **기록 비활성 확인**: `src/`에서 `segment_facts`·`failed_only_intervals`·`window_coverages`를 부르는 곳은 `pipeline/segment_facts.py`·`pipeline/segment_audit.py` 자신뿐이다(grep). Z2-Pipeline 호출·종료 기록·101 G-Z5 해제 없음.
- 화면 확인: 해당 없음(UI 도메인 없음).
- `specs/README.md` 현황·"다음 차례"는 과제 조건(공유 문서 수정 금지)에 따라 바꾸지 않았다 — 통합 쪽에서 108 Done 반영이 남는다.

## 미결 사항

없음. D1~D3은 총괄이 확정했다. T1부터 순서대로 시작한다.

## 후속 연동 (이 스펙 밖)

| ID | 108이 남기는 것 | 순서·관문 |
|---|---|---|
| Z2-Pipeline | `segment_facts(post_merge=…, pre_merge=…, chunks=…, duration_seconds=…, loudness_length=…)` → `AnalysisFacts.segments` | Z4-E 뒤, **101 G-Z5 뒤**. ORM → `SegmentSpan`·`ChunkRow`, 병합 전 구간은 `finalize_source`에서 병합 전에 모은다(092 5절) |
| Backfill | 같은 함수에 `pre_merge=None` | 089 7절 CLI. 102 BACKFILL 규칙상 `processed_unclassified`도 DB 청크로 계산 가능 |
| Z5-Artifact | `window_coverages`·`failed_only_intervals` 재사용 가능 | 히스토그램은 092 `score_histogram` 직접 |
