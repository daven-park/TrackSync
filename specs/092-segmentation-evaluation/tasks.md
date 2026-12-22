# 092 태스크

상태: **Draft**. T1~T4는 D 단독 범위(새 순수 모듈)라 공용 계약 합의와 무관하게 인계할 수 있다. T5는 B/C 합의(contract.md 6절),
T6은 A 합의(5절)와 Dev 조회 승인(spec Q5) 뒤 확정한다. 구현 위임은 총괄의 별도 지시 뒤에 시작한다.

공통

- **구현은 Codex**(codex-relay). 값·이름·시그니처는 [contract.md](contract.md)에서 **그대로 복사**한다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(라인·브랜치 커버리지 100%).
- 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(구문·분기·함수·라인 100%).
- `src/setlister/segmentation/coverage.py`는 순수 Python이다. `numpy`·`setlister.api`·`setlister.ingest`를 import하지 않는다
  (`tests/test_architecture.py`가 막는다). 새 의존성 없음.
- **모델·임계값·병합 간격·최소 후보 길이·`_union` 가중 방식을 바꾸지 않는다.** `spans.py`, `panns.py`, `audioset.py`, `store.py`,
  `pipeline.py`는 수정 파일이 아니다.
- 테스트 파일 맨 위 `pytestmark = pytest.mark.unit`. 고정 포트 서버를 띄우지 않는다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4 | T1 |
| AC-5 | T2 |
| AC-6 | T3 |
| AC-8 | T4 |
| AC-7 | T5 (Draft) |
| — (Dev 실측 비교) | T6 (Draft) |

### T1 구간 시간을 원본·범위·합집합·중복·미분류로 나눠 집계한다

- 담당: Codex
- AC: AC-1(F1 기대값 전부), AC-2(항등식), AC-3(D 결측), AC-4(배타 배분)
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_segment_coverage_matches_fixture_f1` — contract.md 4절 표의 raw·clipped·out_of_range·covered·unclassified·multi_label·
    same/cross/excess와 네 라벨의 raw·clipped·union·exclusive를 `pytest.approx(abs=1e-9)`로 비교
  - `test_segment_coverage_identities_hold` — F1과 아래 입력들에서 2절 항등식 4개: 빈 목록(D=10 → covered 0, unclassified 10),
    D를 넘는 구간만 있는 목록, 같은 라벨이 3중으로 겹친 목록, 세 라벨이 같은 1초에 겹친 목록(multi 1, cross 2)
  - `test_segment_coverage_missing_duration_keeps_raw_only` — D가 `None`, `0`, `-1`, `float("inf")`일 때 `duration_seconds`와
    범위 의존 값·분류별 clipped/union/exclusive가 모두 `None`, raw와 분류별 raw는 값 있음
  - `test_segment_coverage_lists_every_label` — 구간이 없는 라벨도 `labels`에 있고 raw 0.0
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): measure segment coverage against video length` (트레일러 `Task: 092-T1`)
- 메모: `EXCLUSIVE_PRIORITY`, `LabelSeconds`, `SegmentCoverage`, `segment_coverage`만 만든다(2·3절). 구간 경계를 `[0, D]`로 자른
  점들을 정렬해 인접 점 사이 구간마다 덮는 라벨 집합을 구하는 스윕으로 계산한다(중앙점 판정은 `start ≤ m < end`).
  테스트 구간은 `SegmentSpan(start=…, end=…, label=…, confidence=None, model="test@0")`로 만든다(`tests/test_segment_spans.py` 참고).
  F1 기대값은 `Fraction`으로 검산한 값이다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 1초 음량 칸마다 배타 라벨을 정렬하고 음량 길이를 대조한다

- 담당: Codex
- AC: AC-5
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_second_labels_aligns_with_loudness_cells` — F1에서 길이 26, [4]=singing, [5]=None, [6]=bgm, [7]=None, [8]=singing, [25]=singing
  - `test_second_labels_none_without_duration` — D `None`·0이면 `None`
  - `test_loudness_alignment_reports_length_delta` — 4절 네 경우(delta 0, 1, None, None)와 expected·actual 값
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): align segment labels to loudness seconds` (트레일러 `Task: 092-T2`)
- 메모: 칸 k의 중앙은 `(k + min(k + 1, D)) / 2`. T1의 D 결측 판정 함수를 재사용한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 분류별 구간 구조와 가창 점수 분포를 낸다

- 담당: Codex
- AC: AC-6
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_span_statistics_percentiles_and_short_spans` — singing 길이 [10, 20, 30, 40, 100]: count 5, p5 12.0, p50 30.0, p95 88.0,
    short_count 2(30초는 짧지 않음). talk 길이 [29.9999995] 하나는 short_count 0(`candidate_spans`와 같은 1e-6 여유).
    구간 없는 라벨은 count 0, 백분위수 None
  - `test_score_histogram_bins_by_decimal_edges` — 점수 [0.0, 0.0499, 0.05, 0.15, 0.1335, 0.95, 1.0, None] → 칸 0:2, 1:1, 2:1, 3:1, 19:2, missing 1, 길이 20
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): summarize span lengths and singing scores` (트레일러 `Task: 092-T3`)
- 메모: 백분위수는 위치 `p/100 × (n−1)` 선형 보간. `MIN_CANDIDATE_SECONDS`는 `spans.py`에서 import한다. 칸 경계는 3절의 소수 리터럴 19개.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 기존 화면 비율과 새 비율을 나란히 비교한다

- 담당: Codex
- AC: AC-8
- 테스트: unit · `tests/test_segment_coverage.py`
  - `test_compare_shares_reports_legacy_and_duration_ratios` — F1에서 legacy singing 27/39, exclusive singing 22.4/25.4, union talk 7/25.4,
    unclassified 1.5/25.4
  - `test_compare_shares_handles_missing_inputs` — D 결측이면 exclusive·union·unclassified None, legacy는 값 있음. 구간이 없으면 legacy None
- 수정 파일: `src/setlister/segmentation/coverage.py`
- 커밋: `feat(segmentation): compare legacy and duration-based shares` (트레일러 `Task: 092-T4`)
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 (Draft) 프런트엔드 구간 집계 함수

- 담당: Codex · B/C와 contract.md 6절 합의 뒤 확정
- AC: AC-7
- 테스트: unit · `frontend/src/lib/segments.test.ts`의 `segmentCoverage`(F1 기대값, D 결측 null), `exclusiveLabelAt`, `labelsAt`, `percentOf`
- 수정 파일: `frontend/src/lib/segments.ts`
- 커밋: `feat(results): compute segment coverage on the video length` (트레일러 `Task: 092-T5`)
- 메모: 기존 `segmentShares`·`labelAt`과 그 테스트는 지우지 않는다. `segment-timeline.tsx` 전환은 C 태스크다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T6 (Draft) 저장된 분석의 읽기 전용 집계 리포트

- 담당: Codex · A의 기록 키(5절)와 Dev 조회 승인 뒤 확정
- 내용(초안): DB URL과 source id를 받아 `list_segments`·`SourceLoudnessRecord`·`duration_seconds`를 읽기 전용으로 읽고
  `segment_coverage`·`span_statistics`·`score_histogram`·`compare_shares`·`loudness_alignment` 결과를 JSON으로 출력한다.
  쓰기 세션을 열지 않는다. 테스트는 임시 SQLite만 쓴다.
- 위치 후보: `scripts/segment_coverage.py` 또는 A의 소급 등록 도구 안 — A와 정한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT
