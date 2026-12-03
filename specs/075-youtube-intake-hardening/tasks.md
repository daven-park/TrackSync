# 075 태스크

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2 | T1 |
| AC-3 | T2 |

### T1 지원하는 YouTube URL만 접수한다

- 테스트: integration · `tests/test_jobs_youtube.py`의 거절 및 표준 주소 확인. 기존 테스트의 짧은 모의 ID를 유효한 형식으로 교체한다.
- 수정 파일: `src/setlister/api/routers/jobs.py`
- 커밋: `fix(ingest): validate YouTube submissions`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 YouTube 메타데이터 조회를 제한한다

- 테스트: unit · `tests/test_size_check.py`의 실행 시간 상한과 오류 변환, integration · `tests/test_jobs_youtube.py`의 시간 초과 응답.
- 수정 파일: `src/setlister/ingest/size_check.py`
- 커밋: `fix(ingest): bound YouTube metadata lookup`
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT
