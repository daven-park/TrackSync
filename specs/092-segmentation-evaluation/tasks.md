# 092 태스크

이 스펙의 태스크는 T1~T4다. 넷 다 새 순수 모듈 하나와 새 테스트 파일 하나만 바꾸며, 로컬 합성 입력만으로 검증한다.
프런트엔드 함수(옛 T5), 읽기 전용 리포트(옛 T6), A/B/C 연동, Dev 실측은 spec.md "후속 연동" X1~X4로 넘겼다.
구현 위임은 총괄이 따로 배정한다.

상태: T1~T4 완료, 2026-12-22 spec-verify 통과(e2e 포함) — 기록은 spec.md "검증 기록".

공통

- **구현은 Codex**(codex-relay). 값·이름·시그니처는 [contract.md](contract.md) 1~4절에서 **그대로 복사**한다. 5~7절은 이 태스크들의 범위가 아니다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(라인·브랜치 커버리지 100%).
- `src/setlister/segmentation/coverage.py`는 순수 Python이다. `numpy`·`setlister.api`·`setlister.ingest`를 import하지 않는다
  (`tests/test_architecture.py`가 막는다). 새 의존성 없음. `Any`·맨 컬렉션·`# type: ignore` 금지.
- **모델·임계값·평활화·병합 간격·최소 후보 길이·`_union` 가중 방식을 바꾸지 않는다.** `spans.py`, `panns.py`, `audioset.py`, `store.py`,
  `pipeline.py`, 프런트엔드는 수정 파일이 아니다. DB·Dev 데이터·고정 포트 서버를 쓰지 않는다.
- 테스트 파일 맨 위 `pytestmark = pytest.mark.unit`. 실수 비교는 `pytest.approx(abs=1e-9)`.
- 테스트 구간은 `SegmentSpan(start=…, end=…, label=…, confidence=None, model="test@0")`로 만든다(`tests/test_segment_spans.py` 참고).

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4 | T1 |
| AC-5 | T2 |
| AC-6 | T3 |
| AC-7 | T4 |

### T1 구간 시간을 합집합·중첩·중복·미분류로 나눠 집계한다

- 담당: Codex
- AC: AC-1(F1 기대값), AC-2(경계 입력 E1~E6과 항등식), AC-3(D 결측), AC-4(배타 시간)
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_segment_coverage_matches_fixture_f1` — contract.md 4절 F1 표의 raw·clipped·out_of_range·covered·unclassified·multi_label·
    same/cross/excess와 네 라벨의 raw·clipped·union·exclusive
  - `test_segment_coverage_edge_inputs` — 4절 "경계 입력" 표 E1~E5의 기대값(`pytest.mark.parametrize`)
  - `test_segment_coverage_identities_hold` — F1과 E1~E5 모두에서 2절 항등식 4개와 `Σexclusive + unclassified == D`
  - `test_segment_coverage_ignores_input_order` — E6: F1을 뒤집은 목록과 고정 순서로 섞은 목록이 F1 결과와 `==`(모든 필드)
  - `test_segment_coverage_missing_duration_keeps_raw_only` — D가 `None`, `0`, `-1`, `float("inf")`일 때 `duration_seconds`와
    범위 의존 값·분류별 clipped/union/exclusive가 모두 `None`이고 raw와 분류별 raw는 F1 값
  - `test_segment_coverage_lists_every_label` — 구간이 없는 라벨도 `labels`에 있고 raw 0.0
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): measure segment coverage against video length` (트레일러 `Task: 092-T1`) — `f459358`
- 메모: `EXCLUSIVE_PRIORITY`, `LabelSeconds`, `SegmentCoverage`, `segment_coverage`만 만든다(contract.md 2·3절).
  계산은 3절 "경계 이벤트 스윕" 그대로다: 자른 구간마다 시작·끝 이벤트 2개 → 시각으로 정렬 → 라벨별 **활성 수**를 들고 이벤트 시각을 차례로
  방문하며, 다음 시각으로 가기 전에 `[prev, t)` 칸을 재고 그 시각의 이벤트를 **모두** 적용한다. 칸마다 구간 목록을 다시 훑지 않는다(O(n²) 금지).
  같은 라벨 중복은 `clipped − Σunion`. 이 칸 목록 생성은 T2가 재사용하므로 모듈 안 비공개 함수로 둔다. E6의 "섞은 순서"는 `random` 없이 고정 리스트로 쓴다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 1초 음량 칸마다 배타 라벨을 정렬하고 음량 길이를 대조한다

- 담당: Codex
- AC: AC-5
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_second_labels_aligns_with_loudness_cells` — F1에서 길이 26, [4]=singing, [5]=None, [6]=bgm, [7]=None, [8]=singing, [25]=singing
  - `test_second_labels_none_without_duration` — D `None`·0이면 `None`
  - `test_loudness_alignment_reports_length_delta` — contract.md 4절 네 경우(delta 0, 1, None, None)와 expected·actual 값
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): align segment labels to loudness seconds` (트레일러 `Task: 092-T2`) — `e8022fe`
- 메모: 칸 k의 중앙은 `(k + min(k + 1, D)) / 2`. T1의 칸 목록에서 `bisect_right`로 중앙이 든 칸을 찾는다(3절 마지막 문단).
  [7]의 중앙 7.5는 talk 6.5–7.5의 끝(제외)이라 None이다. T1의 D 결측 판정을 재사용한다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T3 분류별 구간 구조와 가창 점수 분포를 낸다

- 담당: Codex
- AC: AC-6
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_span_statistics_percentiles_and_short_spans` — singing 길이 [10, 20, 30, 40, 100]: count 5, p5 12.0, p50 30.0, p95 88.0,
    short_count 2(30초는 짧지 않음). talk 길이 [29.9999995] 하나는 short_count 0(`candidate_spans`와 같은 1e-6 여유).
    구간 없는 라벨은 count 0, 백분위수 None
  - `test_score_histogram_bins_by_decimal_edges` — 점수 [0.0, 0.0499, 0.05, 0.15, 0.1335, 0.95, 1.0, None] → 칸 0:2, 1:1, 2:1, 3:1, 19:2, missing 1, 길이 20
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): summarize span lengths and singing scores` (트레일러 `Task: 092-T3`) — `4b5bc34`
- 메모: 백분위수는 위치 `p/100 × (n−1)` 선형 보간. `MIN_CANDIDATE_SECONDS`는 `spans.py`에서 import한다. 칸 경계는 3절의 소수 리터럴 19개.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T4 기존 화면 비율과 영상 길이 비율을 나란히 비교한다

- 담당: Codex
- AC: AC-7
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_compare_shares_reports_legacy_and_duration_ratios` — F1에서 legacy singing 27/39, exclusive singing 22.4/25.4, union talk 7/25.4,
    unclassified 1.5/25.4
  - `test_compare_shares_handles_missing_inputs` — D 결측이면 exclusive·union·unclassified None, legacy는 값 있음. 구간이 없으면 legacy None
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): compare legacy and duration-based shares` (트레일러 `Task: 092-T4`) — `d6dd822`
- 시도 기록: 첫 시도는 C: 여유 246.9MiB로 되돌렸고, 공간 확보 뒤 `f84b6e0`에서 다시 구현했다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT
