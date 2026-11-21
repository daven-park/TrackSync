# 038 태스크

scripts I/O·공식 외부 플레이어는037과 동일하게 합성 HTTP/실제 브라우저 실행으로 검증한다.
src/앱 프론트 변경 없음. 각 태스크 backend VERIFY는 ruff→format→mypy→pytest-q100,
최종 검증은 고정7단계다. 실제 검수 action에는 시험 판정을 쓰지 않는다.

| AC | 태스크 |
|---|---|
|AC-1,AC-2,AC-3,AC-5|T2|
|AC-4|T1,T2,T3|
|AC-6|T1,T3|

### T1 loopback 영상 출처와 검수 저장을 연결한다
- AC: AC-4,AC-6
- 테스트: 합성 HTTP307/root200/두 Origin POST200/외부·잘못된 포트403/legacy200·원본 action 보존
- 수정 파일: scripts/assist_037_server.py
- 커밋: fix(experiments): use localhost for embedded review playback
- [ ] RED N/A (I/O; 기존127 재생150·localhost PLAYING과 HTTP 미연결 확인) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T2 항목에 공식 플레이어를 바로 표시한다
- AC: AC-1,AC-2,AC-3,AC-4,AC-5
- 테스트: 실제8765 origin/iframe 즉시 표시·3방송 ready/PLAYING·preview시각/끝/다시재생·전환 정리·API 실패/150/153/차단 합성 callback·polling/검색·light/dark375
- 수정 파일: scripts/assist_037.html
- 커밋: fix(experiments): show a ready inline video player for review
- [ ] RED N/A (UI; 기존 지연 iframe/재생 오류 직접 확인) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T3 현재 재생 절차와 검증 범위를 기록한다
- AC: AC-4,AC-6
- 테스트: 원본 config/candidates/action hash 대조, 재생이 판정을 생성하지 않음·직접 원본 링크/legacy 출처·백업
- 수정 파일: docs/experiments.md, specs/038-review-inline-player/REPORT.md, specs/README.md
- 커밋: docs(evaluation): record working inline review playback
- [ ] RED N/A (문서/실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
