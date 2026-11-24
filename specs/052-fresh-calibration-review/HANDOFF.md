# 052 이후 멈춤·재개 경계

현재 준비는 완료 대상으로 한다. 실제 packet은 미검수 12개이며 목표는 정밀도 95%다.
사람 작업은 USER_ACTIONS.md의 직접 청취/판정/봉인이다. 에이전트가 대신 판정하거나
공개 chapter 단서/모델 점수에서 정답을 생성하지 않는다. 실제 root에 checkbox/판정/봉인을 자동 저장하지 않는다.

봉인 전: metadata 검색 오류의 별도 스펙 수정, 서버 복구, SHA·백업 확인 같은 정답과 무관한 작업은 가능하다.
그 밖의 보정 추론·threshold 선택·독립 test 평가는 진행하지 말고 사용자 청취가 필요함을 알린다.
기존 044/046/047/049의 라벨·판정·모델·참조·실행·Issue·Dataset은 덮어쓰지 않는다.

사용자가 봉인했다고 하면:

1. root `E:/TrackSync/experiments/review-052`의 packet SHA와 원래 12창/405 catalog/모두 calibration을 확인한다.
2. 단일 검수자, 직접 청취/예측 미열람, 전체 검수, 봉인 파일 SHA와 append-only 기록의 일치를 검증한다.
3. `uncertain`/`unresolved`/목록 밖 선언을 그대로 보존하고, 제목·가수 정규화 때문에 ID를 임의 변경하지 않는다.
4. 별도 후속 SDD에서 고정 참조의 보정용 추론과 거절 규칙 비교를 준비한다. 기존 consumed test를 재활용해 목표 성능을 주장하지 않는다.
5. calibration을051의 독립 평가로 통과시키지 않는다. 독립 표본/정책 사전 고정/자료 독립성 조건을 별도로 갖춰야 한다.

기존 ML 보류020·021의 서비스 구현/자동 승인, checkpoint 교체, catalog 확대는 여전히 범위 밖이다.
원본 모델·artifact 복원 계보와 Windows UTF-8 실행은 REPORT.md를 참조한다.
