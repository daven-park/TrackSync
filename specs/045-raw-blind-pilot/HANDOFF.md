# 045 이후 이어가기

045는 봉인 확인·새 raw 추출·보정 lock·독립 test 1회 평가·MLflow 기록을 완료했다.
현재 고정 결과는 [REPORT.md](REPORT.md)에 있다. test를 다시 독립 test로 사용하지 않는다.

## 변하지 않는 근거

- 원본044 12/12 봉인, 봉인 SHA488c17040963b7456c0c675781013c6babea430363c2a181691f004b600dc426.
- E:/TrackSync/experiments/review-045. 405곡/810reference창/12query창, raw/norm·전체순위·source/decoded SHA·코드와환경 보존.
- calibration known1/outside4/unresolved1. Oasis2창은같은곡. test known0/outside2/non_singing3/unresolved1.
- raw gap overlap → reject_all. test 수락0, precision과known식별정확도 미정의. 100% 매칭/서비스 성공으로 표현하지 않는다.
- 원래outside선언 중Shawn곡은유일엄격메타데이터일치로파생known. 원본 판정은 수정하지 않았다.
- unknown은사람목록밖선언+엄격제목가수미일치다. alias완전조사나작품부재증명이아니다.
- calibration기반raw와과거cosine임계값의운영점은비대칭. 이 수락비교로거리우열을주장하지않는다.
- test lock SHA72708433a0f1424ae08ad081a99b549f063bb07940a1d3d8f79cebbed49142fd.
- test 결과SHA0de261645fe9a09ca09d731c6fa450a8d2a4e539fcfd06839d97e11453c9ed90.
- test-evaluation-receipt.json evaluations=1. 재실행은기존결과재사용. test를보고조건바꾸면새test가필요하다.
- 새MLflow run/Dataset/Issue ID는root/mlflow-receipt.json. 044준비Dataset은변경하지않았다.

## 다음에 필요한 일과 멈출 지점

사용자는자율후속작업을승인했다. 기존12창재검수·62개전수검수·MLflow수동입력을요구하지않는다.
그러나045의서비스검증실패를우회해020/021을자동구현하지않는다.

다음은새스펙으로양성층화수집을정의할차례다. 모델점수조회전에현재405곡과공개챕터의엄격제목/가수단서를
대조해새방송후보를정하고, 별도root/packet/봉인으로calibration/test를분리한다. 챕터제목은정답이아니다.
실제양성존재는사용자가짧게청취확인해야하며모델예측을보여주지않는다. 이미소비된045 test나037/033개발영상은제외한다.
양성층화표본으로전체서비스분포의정확도나연속SEG재현율을추정하지않는다.
표본수·서비스허용오수락/자동채움비율의제품결정이필요하면근거와선택안을준비한뒤사용자에게요청한다.
새스펙정의전수집/기능확장은이번범위밖이며현재브랜치의서비스자동채움연결은보류다.

오류수정이나새모델/거리/임계값을이test에서조정하더라도개발진단으로만기록한다.
원래reference405·원본봉인·configuration-lock·실행코드파일을고치지않고새root와새protocol을쓴다.

## 읽기 전용 확인

```powershell
. ./.agent-reports/033-env.ps1
# GPU 재추론이나 재채점 없이 고정 결과/파일 재검증
uv run python scripts/evaluate_045.py --stage test
& .venv-gpu/Scripts/python.exe scripts/log_045.py
```

모델checkpoint전체hash확인때문에수분걸릴수있다. JSON결과에reused/scoring_reexecuted=false가나오는지확인한다.
공식실험시간은parts와provenance에있고MLflow게시trace시간은추론시간이아니다.
