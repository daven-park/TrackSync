# 03 — M3 구간 분류 (노래 / 토크)

목표: 처리된 영상에서 노래 구간을 자동으로 찾아 **곡명이 빈 트랙 후보**로 채운다. 사용자는 시각을
찾을 필요 없이 곡명만 입력하면 된다. 곡명 자동 채움은 M4.

선행: M2 완료 (트랙 모델 UI-5.1과 결과 화면이 있어야 한다). 청크 처리기 자리는 ING-7의 스텁
(`ingest/orchestrator.py`의 `stub_processor`)이고, 이 마일스톤이 그 자리를 채운다.

---

## SEG-0 분류기 선택 스파이크 (문서 산출물)

머지되는 코드가 없는 조사 태스크라 TDD 대상이 아니다. 실험 스크립트는 레포 밖(스크래치)에서 돌리고 결과만 남긴다.

### SEG-0.1 후보 분류기를 실제 라이브 클립으로 비교하고 결정을 DESIGN.md 3장에 기록한다
- 후보: librosa 특징 휴리스틱 / inaSpeechSegmenter / PANNs 또는 YAMNet
- 데이터: 노래방송 다시보기에서 노래·토크·BGM이 섞인 구간 몇 개를 직접 라벨링 (오디오는 레포에 넣지 않는다)
- 비교 기준: 노래 구간 경계 정확도, 토크 위 BGM 오탐, CPU 처리 시간, 의존성 무게(TF/torch 여부)
- 산출: DESIGN.md 3장 "구간 분류기 선택" 절에 결정과 근거, 이 파일의 SEG-4 분해
- 커밋: docs: record the singing/talk classifier decision
- [ ] 조사  - [ ] 기록  - [ ] COMMIT

## SEG-1 구간 데이터

### SEG-1.1 구간(source_id, 시작·끝 시각, label)을 저장하고 시작 시각순으로 조회한다
- 테스트: unit — tests/test_segment_model.py::test_segments_are_stored_and_listed_by_start_time
- 수정 파일: src/setlister/api/models.py
- 커밋: feat(api): add segment records
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## SEG-2 청크 결과를 영상 타임라인으로

### SEG-2.1 처리기가 돌려준 청크 내 구간을 청크 시작 시각만큼 밀어 저장한다
- 테스트: unit — tests/test_orchestrator.py::test_process_chunks_stores_returned_segments_with_chunk_offset
  (처리기 반환값은 프로세스 경계를 넘으므로 피클 가능한 단순 튜플/모델)
- 수정 파일: src/setlister/ingest/orchestrator.py
- 커밋: feat(ingest): store classified segments from chunk processing
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### SEG-2.2 청크 겹침(15초) 구간에서 같은 label로 이어지는 구간을 하나로 합친다
- 테스트: unit — tests/test_segment_merge.py::test_merge_joins_same_label_segments_across_chunk_overlap (순수 함수)
- 수정 파일: src/setlister/ingest/segments.py
- 커밋: feat(ingest): merge segments across chunk overlaps
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## SEG-3 트랙 후보로 노출

### SEG-3.1 처리가 끝나면 노래 구간마다 곡명이 빈 트랙(`method=segment`)을 만든다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_creates_track_candidates_for_singing_segments
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): create track candidates from singing segments
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### SEG-3.2 결과 화면에서 곡명이 빈 트랙을 "곡명 입력 필요"로 강조한다
- 테스트: unit — frontend/src/components/track-list.test.tsx
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): highlight untitled track candidates
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## SEG-4 실제 분류기 구현

SEG-0 결정 후 마이크로 태스크로 분해한다 (스텁 처리기 교체, 분류기 래퍼, 필요하면 e2e로 실제 모델 1회 실행).
