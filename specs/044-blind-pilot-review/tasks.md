# 044 태스크

036 검증기/037 표본 함수를 재사용한다. 새 도메인 판정 로직 없이 파일·HTTP·HTML 연결을 실실행으로 검증한다.
I/O/화면 태스크 RED N/A, 합성 자료는 별도 root/port/synthetic=true다. src 커버리지 기준을 바꾸지 않는다.
각 backend VERIFY는 ruff→format→mypy→pytest-q. 최종 고정7단계. 앱 frontend 변경 없음.

|AC|태스크|
|---|---|
|AC-1|T1|
|AC-2,AC-4|T2,T3a|
|AC-3|T3|
|AC-5|T4|

### T1 새 방송의 짧은 청취 packet을 동결한다
- AC: AC-1
- 테스트: 실제 metadata12창/405곡/시간·비중복·구영상배제·SHA·재실행 동일·변조 거절, synthetic fixture
- 수정 파일: scripts/blind_044.py
- 커밋: feat(evaluation): freeze a short blind listening packet
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 명시적 사람 판정을 검증해 저장한다
- AC: AC-2,AC-4
- 테스트: 실제 HTTP synthetic 정상/잘못된종류·ID·선언·hash/중복/변경/재시작/미완료·완료 봉인/Origin·Host·경로·본문
- 수정 파일: scripts/blind_044_server.py
- 커밋: feat(evaluation): persist explicit blind listening decisions
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 한 화면에서 짧게 듣고 저장한다
- AC: AC-3
- 테스트: synthetic 실제 브라우저 전체 흐름/오류·재시도·완료, 실제 packet미입력/iframe, 라이트/다크/375px/콘솔
- 수정 파일: scripts/blind_044.html
- 커밋: feat(review): simplify blind pilot listening
- [x] RED N/A UI - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3a 판정 보존 경계를 정식 회귀 테스트로 남긴다
- AC: AC-2,AC-4
- 유형: 확인 테스트 — T2의 합성 HTTP 실행을 CI에서 재실행 가능하게 보존
- 테스트: e2e tests/test_e2e_blind_review.py::test_blind_review_persists_attested_labels_and_seals_after_restart
- 수정 파일: 없음 (테스트만 추가)
- 커밋: test(evaluation): preserve blind review persistence checks
- [x] RED N/A T2에서 구현 - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 준비 상태와 사람 작업을 보존한다
- AC: AC-5
- 테스트: MLflow 준비 run12 unlabeled/인식·정답 Dataset 없음/재게시 동일·후속 게이트·원본보존·백업
- 수정 파일: scripts/log_044.py, scripts/status_044.py
- 부수 문서: specs/044-blind-pilot-review/USER_ACTIONS.md, HANDOFF.md
- 부수 문서: README.md 구성, docs/experiments.md, specs/README.md
- 커밋: feat(evaluation): record blind pilot readiness and handoff
- [ ] RED N/A I/O·문서 - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
