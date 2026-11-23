# 047 이후 이어가기

새봉인5개의잠긴최초평가를완료했다. test는소비됐으며같은자료의새독립평가로재사용하지않는다.
결과는[REPORT.md](REPORT.md), 실행/MLflow/백업정보는E:/TrackSync/experiments/review-047에있다.

## 고정 결과

- 원본봉인b658e1f50d5ada65971a1145cb8069b3ebcb5b5a6f56ba19fc38e6a0ebe53223.
- 새lock SHA059e3b748b79ffb1703dd6e1638c4234f8ef8a5da15b622e3597628c02350f61.
- 최초결과SHA0e408b7fc0d2fdf8098c836c84e1093a18f0c1b624e02b34fc9f3c3a4441cb44.
- 입력그대로의엄격대조는known1/목록밖선언4다. known은yours,raw13위/cosine5위다.
- raw는보정overlap에따른reject_all로수락0. cosine은1창을수락했다.
  그창은오타정체확인대상이라실제곡오수락으로단정하지않는다.
- 기존045보정6은이미본개발/보정자료로그대로재사용했다. 이전보정전체결과와최대차이0으로같았다.
- 405reference/모델/전처리/규칙을바꾸지않았다. 실제GPU새추론은5창,새학습은없다.
- MLflow 새Dataset5행은원래사람선언+잠긴엄격매핑이다. 046준비Dataset의빈expectations는그대로다.
  run/Dataset/Issue ID는root/mlflow-receipt.json.

## 현재 필요한 것은 텍스트 의미 확인 두 건

사용자에게다음두입력이각각정규곡명을뜻하는지하나의질문으로확인요청했다.

1. There's Noting Holdin' Me Back / Shawn Mendes → There's Nothing Holdin' Me Back / Shawn Mendes (it1440892573)
2. senorita / Shawn Mendes, Camila Cabello → Señorita / Shawn Mendes & Camila Cabello (it1646729872)

E:/TrackSync/experiments/review-047-identity-audit/proposal.json에제안/생성시점/근거/원본SHA를보존했다.
두제안은동결카탈로그와추론전공개곡목단서와일치하지만**아직정답으로승인하지않았다**.
이미최초결과를본후의제안이므로후속확인을독립test정답으로표현하지않는다.
두이름의뜻만필요하고오디오재검수/기존봉인수정/62개전수검수/MLflow수동입력은요구하지않는다.

## 확인 답변을 받으면

사용자는가능한후속작업의자율진행을승인했다. 답변이오면추가허가질문없이다음만진행한다.

1. 원문답변과질문·시각·제안SHA·최초결과SHA를identity-audit의새파일로append-only저장한다.
2. 원래ReviewDocument/target/expected ID/봉인/최초test-results/lock/receipt를바꾸지않는다.
3. 확인된별도정체매핑을저장하고필요하면**이미저장한순위만으로**post-test sensitivity를분석한다.
   원래known과확인정체를구분하고label해석이달라진추가분석임을명시한다. 모델재추론/primary재평가는하지않는다.
4. 추가진단은별도MLflow run/아티팩트·F백업으로기록하고원래primary run/Dataset을덮지않는다.
   새정체해석의분모를최초독립성능으로보고하거나가장좋은숫자로원래결과를대체하지않는다.
5. 이후검수검색의악센트/오타안내와명시적곡ID선택개선은새스펙으로정의한다.
   fuzzy후보는제안일뿐자동정답이아니며기존라벨을자동교정하지않는다.

확인전에는제안두곡을known으로세거나cosine수락을정답으로승격하지않는다.
서비스승인/020/021/새모델·임계값튜닝·전체SEG경계성능은이번평가로확정하지않는다.

## 읽기 전용 재확인

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/evaluate_047.py --stage test
& .venv-gpu/Scripts/python.exe scripts/log_047.py
```

첫명령은입력/lock을검증하고기존결과를재사용한다. 모델전체hash확인에시간이걸릴수있다.
게시한root파일은고정한다. 후속정체확인은별도identity-audit와새run으로기록한다.
