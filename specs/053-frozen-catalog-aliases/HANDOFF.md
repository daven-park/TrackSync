# 다음 작업

이 스펙의 별칭 검색은 완료 후 동결한다. 실제 [검수 화면](http://localhost:8770/)은052의12개 보정 자료다.
[052 USER_ACTIONS](../052-fresh-calibration-review/USER_ACTIONS.md)의 청취/판정/봉인이 사람 작업이다.
에이전트가 정답을 대신 생성하지 않는다. 현재0/12를 사용자 판정 없이 채우거나 봉인하지 않는다.

사람이 봉인했다고 하면052 HANDOFF의 packet/봉인 SHA·단일검수자·전항목·미확정 보존을 확인한 뒤
새 SDD로 보정용 추론을 준비한다. 모델/참조/threshold를 지금 임의로 바꾸지 않는다.
공개 chapter 단서는 정답이 아니며, 검색결과는 현재구간의 모델예측이 아니다.
보정자료를 독립test나95%달성 증거로 쓰지 않는다. 051의 독립성/사전고정/통계 게이트를 유지한다.

실제서버는 기존과 같은 root052/포트8770이다. 별칭은 시작할때SHA를확인해읽는다.
재시작: `MSYS_NO_PATHCONV=1 .venv/Scripts/python.exe scripts/blind_044_server.py --root E:/TrackSync/experiments/review-052 --port 8770`.
별칭없는기존root는기존검색동작이다. sidecar 일부누락/변조는숨기고계속하지말고원본백업으로조사한다.
현재 파일은 catalog-search-{aliases,source,manifest}.json이며 HTTP로는노출하지않는다.

E053/F053에원문과별칭/조건·Gitbundle·검증증거가있다. MLflow는새성능기록을만들지않았고
052 DB/artifact백업계보를유지한다. 예전log052를현재server코드로재게시하면코드SHA차이를거절하는것은정상이다.
당시코드와완료receipt는052 artifact/backup에남아있다. 현재코드와별칭조건은053로구별한다.
020/021 ML보류/서비스승인·새catalog·추가모델은별도결정전실행하지않는다.
