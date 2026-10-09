# 015 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T8 |
| AC-9 | T9 |
| AC-10 | T10 |

## 태스크

### T1 청크 기준 스팬을 영상 기준으로 민다
- AC: AC-1
- 테스트: unit — tests/test_segment_spans.py::test_to_source_spans_applies_chunk_offset
- 수정 파일: src/setlister/segmentation/spans.py
- 커밋: feat(segmentation): shift chunk spans onto the video timeline
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 같은 라벨의 겹치거나 가까운 구간을 합친다
- AC: AC-2
- 테스트: unit — tests/test_segment_spans.py::test_merge_segments_joins_close_spans_with_the_same_label
- 수정 파일: src/setlister/segmentation/spans.py
- 커밋: feat(segmentation): merge overlapping same-label segments
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 30초 이상 `singing` 구간만 트랙 후보로 고른다
- AC: AC-3
- 테스트: unit — tests/test_segment_spans.py::test_candidate_spans_keeps_long_singing_segments_only
- 수정 파일: src/setlister/segmentation/spans.py
- 커밋: feat(segmentation): pick long singing segments as track candidates
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 청크 처리 결과 스팬을 오프셋 적용해 저장한다
- AC: AC-4
- 테스트: unit — tests/test_orchestrator.py::test_process_chunks_stores_returned_spans_with_chunk_offset
- 수정 파일: src/setlister/ingest/orchestrator.py, src/setlister/api/models.py
- 커밋: feat(ingest): store classified segments from chunk processing
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 끝 상태 처리에서 저장된 구간을 병합한다
- AC: AC-5
- 테스트: unit — tests/test_upload_pipeline.py::test_finalize_source_merges_segments_across_chunk_overlap
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): merge stored segments when a job finishes
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 끝 상태 처리에서 노래 구간마다 곡명 빈 후보 트랙을 만든다
- AC: AC-6
- 테스트: unit — tests/test_upload_pipeline.py::test_finalize_source_creates_candidate_tracks_for_singing
- 수정 파일: src/setlister/ingest/pipeline.py, src/setlister/tracklist/service.py
- 커밋: feat(tracklist): create track candidates from singing segments
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 다시 처리해도 후보가 중복되지 않고 곡명을 넣은 트랙은 남는다
- AC: AC-7
- 테스트: unit — tests/test_tracklist_service.py::test_replace_candidate_tracks_keeps_titled_tracks
- 수정 파일: src/setlister/tracklist/service.py
- 커밋: fix(tracklist): keep user-titled candidates when reprocessing
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 기본 처리기로는 구간·후보가 없고 작업은 정상 완료된다
- AC: AC-8
- 유형: 확인 테스트 — T4~T6 이후 처음부터 통과할 수 있다
- 테스트: unit — tests/test_upload_pipeline.py::test_default_processor_yields_no_segments
- 수정 파일: tests/test_upload_pipeline.py
- 커밋: test(ingest): confirm the stub classifier yields no segments
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 타임라인 `segments`가 구간 분류 결과를 준다
- AC: AC-9
- 테스트: integration — tests/test_timeline.py::test_get_timeline_returns_classified_segments
  (기존 청크 기반 `segments` 테스트들은 이 계약으로 바꾼다)
- 수정 파일: src/setlister/api/routers/timeline.py, src/setlister/api/schemas.py
- 커밋: feat(api): return classified segments in the timeline
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T10 곡명 빈 트랙을 강조하고 헤더에 미정 개수를 보여준다
- AC: AC-10
- 테스트: unit — frontend/src/components/track-list.test.tsx ("highlights untitled candidates"), result-header.test.tsx ("counts untitled tracks")
- 수정 파일: frontend/src/components/track-list.tsx, frontend/src/components/result-header.tsx
- 커밋: feat(ui): highlight untitled track candidates
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
