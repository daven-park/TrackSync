# 015 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T2 |
| AC-2 | T3 |
| AC-3 | T4 |
| AC-4 | T5 |
| AC-5 | T1 |
| AC-6 | T7 |
| AC-7 | T6 |
| AC-8 | T8 |
| AC-9 | T10 |
| AC-10 | T9, T10 |
| AC-11 | T11 |
| AC-12 | T12 |
| AC-13 | T13 |
| AC-14 | T14 |
| AC-15 | T15, T16 |

## 기존 테스트 변경

계약이 바뀌어 기존 테스트가 달라지는 곳. 새 동작을 증명하는 테스트로 바꾸는 것이지 통과시키려고 약화하는 것이 아니다.

| 테스트 | 바뀌는 이유 | 태스크 |
|---|---|---|
| tests/test_orchestrator.py, test_upload_pipeline.py, test_resume.py, test_youtube_pipeline.py의 가짜 처리기(`Mock(return_value=None)`, `-> None` 함수, `side_effect=[None, …]`) | `ChunkProcessor`가 `list[SegmentSpan]`을 돌려준다 — 가짜가 `[]`를 돌려주게 한다 | T7 |
| tests/test_timeline.py::test_get_timeline_returns_all_chunks_in_time_order (모듈 docstring 포함) | `segments`가 청크 목록이 아니라 구간 목록이다 → `test_get_timeline_returns_classified_segments`로 대체 | T13 |
| tests/test_timeline.py::test_get_timeline_returns_empty_segments_before_chunking_completes | 이름·의미 유지(구간이 없으면 `[]`) — 청크 분할 전이라는 설명만 "구간이 없으면"으로 | T13 |
| frontend/src/components/job-view.test.tsx의 타임라인 목 (`segments: []`는 그대로, 틀린 `segments`를 거절하는 테스트 추가) | 가드가 `Array.isArray`에서 `isSegmentList`로 | T14 |
| frontend/src/components/track-list.test.tsx::"renders tracks in time order"의 `row.getByText("제목 없음")` | 곡명 없는 행의 보이는 문구가 "곡명 입력 필요" | T15 |
| tests/test_architecture.py | 도메인 패키지 목록에 `segmentation` 추가 (+ 목록에 빠진 패키지를 잡는 가드) | T1 |
| tests/test_db_enums.py | `SegmentLabel` 값 집합 검증 추가 | T1 |

## 태스크

### T1 구간 라벨과 불변 스팬 값 타입을 만든다
- AC: AC-5
- 테스트: unit — tests/test_segment_spans.py::test_segment_span_rejects_invalid_values_and_survives_pickling, tests/test_db_enums.py::test_segment_label_enum_matches_the_erd_value_set, tests/test_architecture.py::test_every_domain_package_is_covered_by_the_layering_guards
- 수정 파일: src/setlister/db/models.py, src/setlister/segmentation/__init__.py, src/setlister/segmentation/spans.py, tests/test_architecture.py, README.md
- 커밋: feat(segmentation): add the immutable segment span value type
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 청크 기준 스팬을 영상 기준으로 민다
- AC: AC-1
- 테스트: unit — tests/test_segment_spans.py::test_to_source_spans_applies_chunk_offset
- 수정 파일: src/setlister/segmentation/spans.py
- 커밋: feat(segmentation): shift chunk spans onto the video timeline
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 같은 라벨의 겹치거나 가까운 구간을 합친다
- AC: AC-2
- 테스트: unit — tests/test_segment_spans.py::test_merge_segments_joins_touching_nested_and_close_spans_of_one_label, ::test_merge_segments_gap_boundary_is_two_seconds_inclusive, ::test_merge_segments_keeps_other_labels_apart_and_ignores_input_order
- 수정 파일: src/setlister/segmentation/spans.py
- 커밋: feat(segmentation): merge overlapping same-label segments
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 병합한 구간의 신뢰도는 길이 가중 평균이고 모델을 잃지 않는다
- AC: AC-3
- 테스트: unit — tests/test_segment_spans.py::test_merge_segments_averages_confidence_by_length_and_is_null_if_any_is_null, ::test_merge_segments_joins_distinct_models
- 수정 파일: src/setlister/segmentation/spans.py
- 커밋: feat(segmentation): weight merged confidence by span length
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 30초 이상 `singing` 구간만 트랙 후보로 고른다
- AC: AC-4
- 테스트: unit — tests/test_segment_spans.py::test_candidate_spans_keeps_long_singing_segments_only
- 수정 파일: src/setlister/segmentation/spans.py
- 커밋: feat(segmentation): pick long singing segments as track candidates
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 구간을 청크별로 저장하고 같은 청크를 다시 저장하면 바꾼다
- AC: AC-7
- 테스트: unit — tests/test_segment_store.py::test_replace_chunk_segments_replaces_only_that_chunks_rows
- 수정 파일: src/setlister/db/models.py (`SegmentRecord`), src/setlister/segmentation/store.py
- 커밋: feat(segmentation): store segments per chunk and replace them on reprocess
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 처리기가 돌려준 스팬을 청크 오프셋을 적용해 저장한다
- AC: AC-6
- 테스트: unit — tests/test_orchestrator.py::test_process_chunks_stores_returned_spans_with_chunk_offset, ::test_process_chunks_stores_nothing_for_a_failed_chunk
- 수정 파일: src/setlister/ingest/orchestrator.py, README.md (+ 기존 테스트의 가짜 처리기 반환값, "기존 테스트 변경" 참고)
- 커밋: feat(ingest): store classified segments from chunk processing
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 끝 상태 처리에서 저장된 구간을 병합한다
- AC: AC-8
- 테스트: unit — tests/test_segment_store.py::test_merge_stored_segments_replaces_rows_with_the_merged_result, tests/test_upload_pipeline.py::test_finalize_source_merges_segments_across_chunk_overlap
- 수정 파일: src/setlister/segmentation/store.py, src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): merge stored segments when a job finishes
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 후보 트랙을 다시 만들되 곡명이 있는 트랙은 남기고 겹치는 구간은 건너뛴다
- AC: AC-10 (서비스 쪽)
- 테스트: unit — tests/test_tracklist_service.py::test_replace_candidate_tracks_creates_untitled_segment_tracks, ::test_replace_candidate_tracks_keeps_titled_tracks_and_skips_their_spans, ::test_replace_candidate_tracks_overlap_rules
- 수정 파일: src/setlister/tracklist/service.py
- 커밋: feat(tracklist): replace untitled track candidates from segment spans
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 끝 상태 처리에서 노래 구간마다 곡명 빈 후보 트랙을 만든다
- AC: AC-9, AC-10
- 테스트: unit — tests/test_upload_pipeline.py::test_finalize_source_creates_candidate_tracks_for_singing, ::test_finalize_source_twice_keeps_one_candidate_and_the_titled_track
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): create track candidates when a job finishes
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 재시작 재처리도 같은 끝 상태 처리를 거쳐 중복이 없다
- AC: AC-11
- 유형: 확인 테스트 — `reprocess_sources`가 이미 `finalize_source`를 부르므로 T10 이후 처음부터 통과할 수 있다
- 테스트: unit — tests/test_resume.py::test_reprocess_sources_adds_no_duplicate_segments_or_candidates
- 수정 파일: tests/test_resume.py
- 커밋: test(ingest): confirm restart reprocessing does not duplicate segments
- [x] RED N/A (T10에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 기본 처리기로는 구간·후보가 없고 작업은 정상 완료된다
- AC: AC-12
- 유형: 확인 테스트 — T7~T10 이후 처음부터 통과할 수 있다
- 테스트: unit — tests/test_upload_pipeline.py::test_default_processor_yields_no_segments
- 수정 파일: tests/test_upload_pipeline.py
- 커밋: test(ingest): confirm the stub classifier yields no segments
- [x] RED N/A (T7·T10에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 타임라인 `segments`가 구간 분류 결과를 준다
- AC: AC-13
- 테스트: integration — tests/test_timeline.py::test_get_timeline_returns_classified_segments (기존 청크 기반 `segments` 테스트를 이 계약으로 바꾼다)
- 수정 파일: src/setlister/api/routers/timeline.py, src/setlister/api/schemas.py, tests/test_timeline.py
- 커밋: feat(api): return classified segments in the timeline
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T14 프런트엔드 타임라인 가드가 구간 모양을 검사한다
- AC: AC-14
- 테스트: unit — frontend/src/lib/segments.test.ts ("accepts well-formed segments", "rejects bad labels, times and confidence"), frontend/src/components/job-view.test.tsx ("shows the load error for malformed segments")
- 수정 파일: frontend/src/lib/segments.ts, frontend/src/components/job-view.tsx
- 커밋: feat(ui): validate classified segments in the timeline response
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T15 곡명 빈 트랙 행에 "곡명 입력 필요"를 보인다
- AC: AC-15 (행)
- 테스트: unit — frontend/src/components/track-list.test.tsx ("highlights untitled candidates")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): highlight untitled track candidates
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T16 헤더에 곡명 미정 개수를 보인다
- AC: AC-15 (헤더)
- 테스트: unit — frontend/src/components/result-header.test.tsx ("counts untitled tracks"), frontend/src/components/job-view.test.tsx ("passes the untitled count to the header")
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/job-view.tsx
- 커밋: feat(ui): show how many tracks still need a song name
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
