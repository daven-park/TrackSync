# 041 태스크

src TDD/100%·scripts는合成metadata HTTP/브라우저로검증한다. 실제검수자료에시험판정을쓰지않는다.
AC-1→T1,T2 / AC-2→T2,T3 / AC-3→T2,T3,T4. backend VERIFY ruff/format/mypy/pytest-q,최종고정7단계.

### T1 Music 오디오 metadata를 검증한다
- AC: AC-1
- 테스트: unit tests/test_review_music.py::test_music_audio,::test_reject_non_music_audio
- 수정 파일: src/setlister/pipeline/review_youtube.py
- 커밋: feat(pipeline): validate music audio tracks
- [ ] RED - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T2 검색과 추가를 Music 오디오로 제한한다
- AC: AC-1,AC-2,AC-3
- 테스트: 합성provider ATV/OMV/UGC/누락/private/live/장애·기존ID우회·실제IU조회·동시/cache/receipt/재시작
- 수정 파일: scripts/review_youtube_040.py,scripts/review_catalog_039.py
- 커밋: feat(experiments): restrict review sources to music audio
- [ ] RED N/A I/O - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T3 Music 음원 전용 결과를 표시한다
- AC: AC-2,AC-3
- 테스트: 합성root 실제검색/추가/교정/export/MLflow·Music링크만·iframe·375light/dark·오류
- 수정 파일: scripts/assist_037.html
- 커밋: feat(experiments): show music only review results
- [ ] RED N/A UI - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T4 음원 제한과 보존 결과를 기록한다
- AC: AC-3
- 테스트: 원본SHA/기존action prefix/E증거/F백업
- 수정 파일: docs/experiments.md,README.md,specs/README.md,specs/041-music-only-review/REPORT.md (문서 묶음)
- 커밋: docs(evaluation): document music only review
- [ ] RED N/A 문서 - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
