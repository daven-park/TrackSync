# 017 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 백엔드만 바뀐다 (프론트엔드 무변경). VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (라인+브랜치 100%).
- 테스트는 네트워크·`data/setlister.db`·실제 오디오 다운로드를 쓰지 않는다. 오디오는 합성 신호(220Hz 배음 톤 + 비브라토 = singing, 백색 잡음 = talk)를
  `tmp_path`에 쓴다. 합성 오디오는 시드 고정 `numpy.random.default_rng`로 만들어 결정적이다.
- numpy·librosa·soundfile 반환값은 바로 구체 타입(`npt.NDArray[np.float32]`, `float`, `list[...]`)으로 감싼다 (CONTRIBUTING.md 3.1). `Any`·`# type: ignore` 금지.
- `heuristic`·`audioset`은 `ml` 그룹(numpy·librosa)만 쓴다. torch·panns-inference는 `scripts/spike_017.py`에서만 import하고 pyproject는 건드리지 않는다.
- `scripts/spike_017.py`는 mypy·커버리지 밖이지만 ruff는 적용된다 (T11에서 `ruff check .`가 잡는다).
- 스파이크 실행(T11)은 디스크 여유 500MB 미만이면 멈춘다. 오디오·체크포인트는 커밋하지 않는다.
- 결정 규칙(R7) 재측정은 최대 두 번의 임계값 조정까지. 시도마다 results.json `runs`에 남긴다.

## 기존 테스트 변경

없음. 새 모듈·새 파일만 추가한다. 단 T10은 `tests/test_architecture.py`에 테스트 함수를 하나 더한다 (기존 단언은 그대로).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |
| AC-6 | T4 |
| AC-7 | T5, T6 |
| AC-8 | T5 |
| AC-9 | T7 |
| AC-10 | T8 |
| AC-11 | T9 |
| AC-12 | T10 |
| AC-13 | T11 (데이터·결과), T13 (보충 재채점), T12 (문서) |

## 태스크

### T1 같은 라벨의 연속 프레임을 구간 하나로 묶는다
- AC: AC-1, AC-2
- 테스트: unit — tests/test_segment_frames.py::test_spans_from_frame_labels_groups_runs_and_averages_confidence, ::test_spans_from_frame_labels_rejects_mismatched_lengths_and_accepts_empty
- 수정 파일: src/setlister/segmentation/frames.py (새 파일; 순수 Python)
- 커밋: feat(segmentation): turn frame labels into spans
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 AudioSet 프레임별 확률을 singing·humming·bgm·talk 라벨과 신뢰도로 바꾼다
- AC: AC-3, AC-4
- 테스트: unit — tests/test_segment_audioset.py::test_labels_from_audioset_applies_the_decision_order (parametrize, 분기마다 한 행: singing·singing이 speech에 짐→talk·humming·bgm·bgm이 speech에 막힘→talk·임계값 인자), ::test_labels_from_audioset_names_the_missing_classes
- 수정 파일: src/setlister/segmentation/audioset.py (새 파일; numpy)
- 커밋: feat(segmentation): map AudioSet probabilities to segment labels
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 합성 오디오의 1초 프레임을 휴리스틱으로 singing·talk로 가른다
- AC: AC-5
- 테스트: unit — tests/test_segment_heuristic.py::test_heuristic_frame_labels_separates_a_tone_from_noise
- 수정 파일: src/setlister/segmentation/heuristic.py (새 파일; librosa). `flatness_max`·`harmonic_min` 기본값은 합성 테스트가 안정적으로 통과하도록 정하고 그 값을 실측에도 쓴다
- 커밋: feat(segmentation): label audio frames with a librosa heuristic
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 오디오 파일 경로 하나로 휴리스틱 구간 목록을 돌려준다 (`SegmentClassifier` 시그니처)
- AC: AC-6
- 테스트: unit — tests/test_segment_heuristic.py::test_heuristic_classifier_covers_the_whole_file_with_singing_and_talk
- 수정 파일: src/setlister/segmentation/heuristic.py
- 커밋: feat(segmentation): add the heuristic baseline classifier
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 챕터·규칙·원곡 길이로 약한 정답 구간을 만든다
- AC: AC-7, AC-8
- 테스트: unit — tests/test_segment_eval_labels.py::test_weak_labels_core_keywords_and_unknown_durations, ::test_weak_labels_cut_the_core_at_the_chapter_end_for_a_short_chapter
- 수정 파일: src/setlister/pipeline/segment_eval.py (새 파일; 순수 Python)
- 커밋: feat(pipeline): derive weak labels from chapters and song lengths
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 manifest의 곡 패턴·키워드가 실제 챕터 제목을 의도대로 가른다
- AC: AC-7 (R1·R2의 실제 규칙 검증)
- 테스트: unit — tests/test_spike_manifest.py::test_manifest_rules_classify_the_real_chapter_titles (manifest.json을 읽어 A·B·C의 실제 제목 — 곡·하이픈이 든 토크·불확실·bgm — 을 `weak_labels`로 통과시킨다. 네트워크 없음)
- 수정 파일: data/spike-017/manifest.json (영상 메타·rules·키워드, `durations`는 빈 객체 — T11이 채운다)
- 커밋: feat(spike): add the 017 manifest with weak-label rules
- [x] RED (manifest.json를 치운 채 실행 → FileNotFoundError 3건)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 정답 구간 목록을 CSV로 쓰고 같은 목록으로 읽는다
- AC: AC-9
- 테스트: unit — tests/test_segment_eval_labels.py::test_labels_csv_round_trips_with_three_decimals
- 수정 파일: src/setlister/pipeline/segment_eval.py
- 커밋: feat(pipeline): read and write label CSV files
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 정답 구간 위의 1초 프레임으로 혼동 행렬과 singing 정밀도·재현율을 센다
- AC: AC-10
- 테스트: unit — tests/test_segment_eval_metrics.py::test_frame_metrics_counts_a_confusion_matrix_over_labeled_frames_only
- 수정 파일: src/setlister/pipeline/segment_eval.py
- 커밋: feat(pipeline): measure frame-level confusion of a classifier
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 후보 재현율과 토크 시간당 거짓 후보 수를 센다
- AC: AC-11
- 테스트: unit — tests/test_segment_eval_metrics.py::test_candidate_metrics_counts_recall_and_false_candidates_per_talk_hour
- 수정 파일: src/setlister/pipeline/segment_eval.py
- 커밋: feat(pipeline): measure candidate recall and false candidates
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 api·ingest·db가 새 ML 모듈과 평가 파이프라인을 import하지 못하게 막는다
- AC: AC-12
- 테스트: unit — tests/test_architecture.py::test_api_ingest_and_db_do_not_import_the_classifier_or_eval_modules
- 유형: 확인 테스트 — 지금 코드가 이미 규칙을 지킨다(T1~T9 이후 새 모듈이 존재해야 가드가 의미 있다). RED는 `N/A (가드 테스트, 현재 위반 없음)`; 대신 임시로 위반 import를 넣어 실패하는 것을 확인한 뒤 되돌린다
- 수정 파일: 없음 (테스트만)
- 커밋: test(architecture): keep classifier and eval modules out of api, ingest and db
- [x] RED N/A (가드 테스트, 현재 위반 없음 — db에 heuristic import를 임시로 넣으면 실패하는 것을 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 세 영상으로 두 분류기를 돌려 평가셋 라벨과 측정 결과를 남긴다
- AC: AC-13 (데이터)
- 테스트: 문서·데이터 — 단위 테스트 없음 (스크립트는 커버리지·mypy 밖). 확인: `uv run ruff check .`, 스크립트 `--video A|B|C` 실행, labels/*.csv·results.json이 생성됨
- 수정 파일: scripts/spike_017.py, data/spike-017/manifest.json (`durations` 채움), data/spike-017/labels/{0LG-tokJBaI,Yq579UGqkAU,ck7vtNHI8mw}.csv, data/spike-017/results.json
- 커밋: feat(spike): run 017 classifier comparison
- [x] RED N/A (실험·데이터 태스크, 단위 테스트 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 DESIGN.md·segmentation.md·README에 분류기 결정을 기록한다
- AC: AC-13 (문서)
- 테스트: 문서 — spec-verify에서 DESIGN.md 3장 "구간 분류기 선택"의 표·선택·임계값·탈락 사유·라벨 한계와 segmentation.md ML 경계 표, specs/README.md ML 보류 표를 확인
- 수정 파일: DESIGN.md, docs/contracts/domains/segmentation.md, specs/README.md
- 커밋: docs(design): choose PANNs CNN14 for segment classification
- [x] RED N/A (문서 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 캐시된 PANNs 확률로 후보 규칙·임계값·병합 간격 격자를 오프라인 재채점한다
- AC: AC-13 (데이터, 보충)
- 테스트: 데이터 — 단위 테스트 없음 (스크립트 글루, 커버리지·mypy 밖). 확인: `uv run ruff check .`, `--rescore` 실행 후 results.json `supplementary`에 두 후보 규칙의 격자가 있음. 네트워크·추론 없음
- 수정 파일: scripts/spike_017.py, data/spike-017/results.json
- 커밋: feat(spike): rescore 017 candidates from cached probabilities
- [x] RED N/A (데이터 태스크, 단위 테스트 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
