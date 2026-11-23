# 046 이후 이어가기

046은 새 독립test **5창/100초**의 수집 준비를 완료했다. 현재 실제 청취 정답은 아직 없다.
사용자가 직접 해야 하는 것은 [USER_ACTIONS.md](USER_ACTIONS.md)의5개청취·봉인뿐이다.

## 입력과 역할

- 화면 http://localhost:8768/, root E:/TrackSync/experiments/review-046.
- packet SHA `086eac64cae48758619ace9994cd835988391e9d13ef8c680a9a89d1d93e3325`.
- 새방송 pCYI6GrRGS0, test5창(엄격제목가수단서3곡+전역표본2). 단서는정답이아니다.
- 기존405곡그대로. source045의reference-manifest/원래packet을SHA로참조한다. 모델추론/재학습은0회다.
- 045 inputs/calibration.json의6창은 **이미점수를본보정/개발자료**로재사용한다.
  private/reused-calibration.json은원래bytes이고private/calibration-lineage.json이원래packet/검수/hash/결과를참조한다.
  원래known1/outside4/unresolved1,raw거리overlap→reject_all이었음을숨기지않는다.
- 045의소비된test는재사용하지않는다. 새로운046packet에045라벨의packet SHA를대입하거나옮겨쓰지않는다.
- 새준비MLflow는5행expectations0/collection_preparation Trace5개다. IDs는root/mlflow-receipt.json.
  기존045의봉인Dataset·준비044Dataset은바꾸지않았다.

## 상태만 먼저 확인

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/status_044.py --root E:/TrackSync/experiments/review-046
```

**/api/state·/api/export·reviews.jsonl·봉인된review.json·test-review.json을도구출력으로읽지않는다.**
status는내용없이저장수/봉인여부만표시한다. test5만표시하는것이정상이며새calibration항목은없다.
봉인시만드는test split은후속configuration lock전까지opaque bytes복사/hash검증만허용한다.
사용자직접청취/봉인전에는그외정답/정확도/인식수락을만들지않는다.

## 봉인 뒤 자동 진행

1. 새평가스펙을정의한다. 045보정용6개와raw/모델/정규화전norm·405reference의원래SHA를검증한다.
2. 그보정용만읽고모든전처리/점수/집계/거절/제외/시간분모를명시해조건과코드SHA를잠근다.
   이전045의configuration lock은이번새test의잠금이아니다. 보정자료가이미점수를본자료임을명시한다.
3. 새test의20초오디오/raw를소량추출하고source/decoded SHA·실제길이/실패/시간을보존하며오디오는삭제한다.
4. 잠금을검증한뒤새test정답을1회평가한다. 미확정은NONE/음성으로바꾸지않고수락0/known0분모는null로표시한다.
5. test를본모델/threshold/카탈로그변경은새독립test가필요하다. 서비스품질기준은이tiny pilot의3개단서로대체하지않는다.
6. 새사람봉인/결과/MLflow SQLite·artifact를F에다시백업한다. 이번준비백업은향후사람판정을자동미러하지않는다.

사용자는가능한후속작업의자율진행을승인했다. 판정후엔불필요한재확인없이이절차를계속한다.
실제청취는에이전트가대신확정할수없다.020/021/서비스승인·연속SEG경계/전체재현율은보류다.

## 조사 이력

첫180목록/14미사용음악방송은엄격표식조건에서eligible0이었다.
무표식형식을추가한360목록/첫24방송은23성공/1프로세스실패/eligible1이었다.
실패ID재시도는성공했으나단서0이었다. 다른채널3검색×8결과에서23개고유영상을조회했으나추가eligible은없었다.
총47개고유후보/실패·원문·탈락사유와3차조사는review-046-attempt-1/2/3및현재root의prior-attempt에보존했다.
그뒤라벨/점수조회없이보정용재사용+새test1방송으로최종수집계획을바꿨다.
제목/가수기준·405곡을완화하거나정답을맞춰만든것이아니다. 단서3개는actualknown3개를보장하지않는다.
