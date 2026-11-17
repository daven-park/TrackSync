# 036 태스크

순수 라벨 검증만 src에 두고 CLI/검수 HTML은 scripts에 둔다. 앱 프론트/DB/API/lock 변경 없음.
실제62챕터에 가짜 reviewed/reviewer/정답을 쓰지 않는다. 실행·UI 검증의 라벨은 별도 합성 packet만 사용한다.
백엔드 태스크 VERIFY: ruff→format→mypy→pytest -q(100%). 최종은 고정7단계, 포트/DB 전제 확인.
정적 검수 도구는 실제 브라우저에서 light/dark/375px·초안 편집/입출력을 확인한다. 앱 프론트 코드는 변경하지 않는다.

| AC | 태스크 |
|---|---|
| AC-1, AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T5 |

### T1 독립 검수의 완전성과 명시적 정답을 검사한다
- AC: AC-1, AC-2
- 테스트: unit `tests/test_label_review.py::test_review_digest_preserves_explicit_none_and_uncertainty`, `::test_review_rejects_incomplete_or_biased_labels`(parametrize)
- 수정 파일: `src/setlister/pipeline/label_review.py`
- 커밋: feat(pipeline): validate independent temporal label reviews
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 모델 예측 없는 검수 packet을 만든다
- AC: AC-3
- 테스트: 실제 metadata로 packet 생성,62챕터/400곡/원본SHA·개발영상 비중복·모델출력 없음 확인
- 수정 파일: `scripts/review_036.py`
- 커밋: feat(experiments): freeze blind review packets
- [x] RED N/A (I/O 실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 검수 화면에서 구간별 초안을 편집하고 저장한다
- AC: AC-4
- 테스트: 합성 packet의 브라우저 수동곡검색/구간추가·삭제/JSON내보내기·불러오기·오류/로컬초안복구, 실제 packet0/62 유지
- 수정 파일: `scripts/review_036.html`, `scripts/review_036.py`
- 커밋: feat(experiments): add the blind listening review workspace
- [x] RED N/A (브라우저 실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 검증된 사람 선언 라벨을 해시별로 봉인한다
- AC: AC-5
- 테스트: 합성 packet+라벨의 seal/readback·원본bytes/hash·MLflow tooling-validation 등록, 실제 미검수 초안 거절
- 수정 파일: `scripts/review_036.py`
- 커밋: feat(experiments): seal declared review evidence before evaluation
- [x] RED N/A (I/O 실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T5 실제 검수 화면과 후속 평가 게이트를 남긴다
- AC: AC-6
- 테스트: 실제62챕터 미검수 화면·metadata/검수 절차/역할·거리·test/020 게이트·백업 확인
- 수정 파일: `docs/experiments.md`, `specs/036-blind-label-review/REPORT.md`
- 커밋: docs(evaluation): document independent review and service evaluation gates
- [ ] RED N/A (문서/실행 태스크) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
