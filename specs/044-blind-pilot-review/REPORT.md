# 044 짧은 블라인드 청취 준비 결과 (2026-11-23)

새 공개 방송의20초 표본12개를 준비했다. **실제 청취 정답·인식 성능 평가 완료가 아니라 수집 준비 완료**다.
에이전트가 할 수 있는 packet·저장·봉인·화면·MLflow 준비를 끝냈고 다음 단계는 실제 사람이 듣는 작업이다.

|항목|결과|
|---|---|
|calibration 방송|2E5P68G2Qd4 · 2026-10-22 방송 · 6창|
|test 방송|Vo_S64wox3U · 2026-10-14 방송 · 6창|
|표본|각 방송 공개 노래 챕터 기반4개+전역2개, 서로 겹치지 않는20초|
|음성 청취 예산|240초(4분), 판정 입력 시간 별도|
|카탈로그|042에서 확장한405곡을 새 정답 보기 전에 동결|
|packet SHA|7b28a0ec5b7b05386f0207e700dc4341cd338e74a6ad7e0db75c2cc248ee5cba|
|준비 시 사람 판정|0/12 · 기대 정답0개|
|새 모델 추론/학습|0회|

선정은 같은 공개 채널 최근35개 중 기존 개발 ID를 제외하고 제목에 명시적 노래방이 있는 첫2개다.
노래 챕터 표본은 정답이 아닌 metadata-enriched sampling이며 영상 전역 표본과 별도로 기록했다.
기존033 A/B/D·037 방송3개는 재사용하지 않았다. 원본 챕터 제목/검색 목록/도구 버전·SHA는 비공개 로컬 증빙으로 보존하며
검수 화면은 예측·점수·원본 챕터 제목을 표시하지 않는다.

## 사람에게 제공하는 것

[청취 화면](http://localhost:8766/)에서 직접청취·모델결과미열람을 확인하고 한 항목씩 판정한다.
공식 iframe API는 자동재생 없이 준비되며 재생 버튼은 소수초 start/end로20초를 재생한다.
실제 영상에서 PLAYING 상태와 지정 종료5047.126초에서 ENDED 상태를 확인했다. 직접 청취해 곡명을 판정한 것은 아니다.

노래·말소리·BGM·섞임/모름을 구분하고 노래일 때만405곡 수동 검색/목록 밖 제목·가수/곡명 모름을 선택한다.
저장은append/fsync, 중복 재전송은 재사용, 수정은 새 줄, 서버 재시작 후 복구한다.
모든 항목을 명시적으로 저장해야 봉인할 수 있다. 미확정은unresolved이며 NONE/토크 정답으로 바꾸지 않는다.
봉인은 사람의 선언/자료 형식 검사이지 실제 청취를 자동 입증하는 기능이 아니다.

[사용자 작업](USER_ACTIONS.md)은 이번12개뿐이다. 기존62개/73개 전수 재검수·JSON/MLflow 수동 입력은 요구하지 않는다.

## 기록과 검증

[MLflow 준비 run](http://127.0.0.1:5050/#/experiments/1/runs/cc4975c95427487dae94bec91f4489f3)에
Dataset `d-31de6357dd85424ebac84c239a5e4ef1`의 입력12개·빈 expectations·준비 Trace12개를 보존했다.
역할은blind_pilot_unreviewed/collection_preparation, recognition_scored=false, independent_test eligibility=false(청취·설정 잠금 전)다.
이는 실제 추론 Trace·인식 처리 시간·정확도·HUMAN 피드백이 아니다. 동일 입력으로 재게시하면 같은 run을 사용한다.

- 실제 packet: source SHA/12창·405곡·시간·중복·구영상 배제/반복 동일성/변조 거절.
- 합성 실제 HTTP: 선언·곡ID·음성종류·hash·경로·Origin·Host·본문 크기·중복·수정·불완전 봉인 거절·완료 봉인·재시작18개 확인.
- 정식 e2e 회귀 테스트: 독립 임시 packet/DB 없는 loopback 서버에서 판정 검증·중복·미확정·봉인·재시작을 재실행한다.
- 합성 브라우저: 저장 실패와 재시도/곡 검색0개·선택/자동 다음/이전·건너뛰기/미확정/완료·봉인/목록 실패·재연결·빈 상태.
- 실제 브라우저: 두 방송 iframe 준비, 라이트·다크·375px(가로 넘침 없음), 콘솔 오류0, 실제 판정0/12 유지.
- 내용 없는 readiness 명령: 실제0/12, 합성 sealed 자료의calibration/test 분리·재실행·split 변조 거절을 확인했다.

실험은E:/TrackSync/experiments/review-044, 개발 진단은review-043, 실제 판정은각root에별도저장한다.
043/044와MLflow online SQLite snapshot·artifact·실행 증빙은F:/TrackSync/experiment-backups의 별도 snapshot에 보존한다.
원본 data/catalog.csv·answers.csv·400곡 참조·037의8개 사람 판정은 변경하지 않았다.

## 다음 게이트

[HANDOFF](HANDOFF.md)의status 명령으로 준비 수만 확인한다. 봉인 후에만 보정용·test 파일을 분리하며 test 정답은 먼저 읽지 않는다.
045에서 calibration 자료만 이용해 공식 raw CLEWS 거리·새 raw/norm 입력·거절/집계·측정 분모를 사전 고정하고 test1회를 준비한다.
기존 정규화 캐시로 raw를 복원하거나 기존 cosine threshold를 raw에 적용하지 않는다.
표본이 부족하면 그 부족을 보고하며, 이12개만으로 전체 SEG 경계/누락/BGM 오수락률이나 서비스 승인 수치를 만들지 않는다.
020/021·모델 학습·운영 승격은 진행하지 않았다.

## 최종 소프트웨어 검증

```text
============== 566 passed, 176 deselected, 8 warnings in 35.31s ===============
============== 170 passed, 572 deselected, 2 warnings in 14.94s ===============
736 passed, 6 deselected, 8 warnings in 63.65s (0:01:03)
========== 5 passed, 1 skipped, 736 deselected, 2 warnings in 19.69s ==========
```

src 라인·브랜치100%(2701 statements/514 branches, miss0/partial0). 파일별 원문표와AC 대조는[spec 검증 기록](spec.md)에 있다.
