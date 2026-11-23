# 046 태스크

src 순수선정로직은 unit TDD/strict mypy/100% line·branch. 실험 I/O는 합성/실제 metadata/MLflow로확인하며RED N/A.
태스크별 ruff→format→mypy→pytest-q. 마지막고정7단계. 기존검수UI/앱/운영DB는변경하지않는다.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-1 | T1a |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T2,T4 |

### T1 엄격한 공개 챕터 단서를 고른다
- AC: AC-1
- 테스트: unit tests/test_catalog_sampling.py::test_catalog_chapter_hints, ::test_hints_preserve_inputs_and_deduplicate_per_video
- 수정 파일: src/setlister/pipeline/catalog_sampling.py
- 커밋: feat(evaluation): select strict catalog chapter hints without gold labels
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T1a 명시적 문맥에서 무표식 노래 챕터를 인식한다
- AC: AC-1
- 테스트: unit tests/test_catalog_sampling.py::test_unmarked_hints_require_explicit_context
- 수정 파일: src/setlister/pipeline/catalog_sampling.py
- 추가 이유: T2 실제공개metadata에서신청곡챕터는🎤표식이없음. 제목/가수엄격조건은유지한다.
- 커밋: feat(evaluation): recognize unmarked chapter hints in explicit music context
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 점수 없는 새 청취 packet을 동결한다
- AC: AC-2,AC-4
- 테스트: 합성 discovery/목록변조/부족/재실행거절·보조검색·최종새test5창/보정6계보·실제405불변/비중복/공개비노출·원본봉인SHA
- 수정 파일: scripts/prepare_046.py
- 커밋: feat(experiments): freeze catalog-enriched listening windows from new broadcasts
- [x] RED N/A 실험 I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 기존 검수 도구를 새 packet으로 확인한다
- AC: AC-3
- 테스트: tests/test_e2e_blind_review.py::test_blind_review_persists_attested_labels_and_seals_after_restart; 실제 root 읽기전용 HTTP·브라우저 light/dark/375px·private차단
- 유형: 확인 테스트 — 기존044에서 저장/복구/봉인/화면을 구현했다. 새기능/새UI를만들지않는다.
- VERIFY: backend소스변경없음으로T2전체게이트를재사용하고기존e2e/실제HTTP·브라우저를확인한다.
- 수정 파일: specs/046-catalog-positive-review/USER_ACTIONS.md (실행 URL/방법), 기존 서버 런타임만 시작
- 커밋: docs(review): prepare the catalog-positive listening screen
- [ ] RED N/A 044 재사용 - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T4 미검수 준비 이력을 보존한다
- AC: AC-4
- 테스트: 새MLflow run/Dataset5행 expectations0/Trace5개·재게시재사용·원본044/045불변·E/F SHA백업
- 수정 파일: scripts/log_046.py, specs/046-catalog-positive-review/HANDOFF.md
- 부수 문서: README.md 구성, docs/experiments.md, specs/README.md
- 커밋: feat(experiments): preserve unlabeled positive-collection lineage
- [ ] RED N/A 실험 I/O - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
