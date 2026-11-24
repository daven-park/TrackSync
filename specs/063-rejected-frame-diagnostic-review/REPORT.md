# 063 전체 거절 프레임의 최소 진단 검수 준비

062의새47구간은고정θ0.5815728306770325에서모두거절됐다.
아직정답이없으므로정밀도/정답채움률은평가하지않는다. catalog coverage와실제음성내용/거절오류를구분할최소8개를준비했다.

| channel metadata host | 최고점 거절 | 무작위 거절 대조 | 합계 |
|---|---:|---:|---:|
| 징버거 | 1 | 1 | 2 |
| 릴파 | 1 | 1 | 2 |
| 주르르 | 1 | 1 | 2 |
| 비챤 | 1 | 1 | 2 |

8개는20초씩총160초다. 기존12개/62개전체재검수는없다.
source별점수가가장높은거절1개와나머지중seed고정무작위1개를골라화면순서를섞었다.
이선정은모델점수를본뒤정한목적성개발진단이다. 독립정밀도/전체정확도/운영95%추정표본이아니다.
게임/같이보기/토크·BGM이섞일수있으며metadata host가실제가창자독립성을보장하지않는다.

## 사람 작업

[검수 화면](http://localhost:8773/)에서8개를듣고실제내용을저장한뒤봉인한다.
직접가창이면노래를부름,녹음재생/배경음이면배경음악,말소리/섞임·모름은그대로선택한다.
곡명을알수있으면동결catalog/동일ID provider alias검색을사용하고목록밖곡명/가수는직접입력할수있다.
모델예측/점수/공개곡명hint는검수API에제공하지않는다. 사람대신판정/봉인하지않았다.
현재reviewed0/8,새human labels0,미검수봉인거절422·저장프로토콜검증을확인했다.
봉인기록은prior recognition_scored=true/predictions_exposed_to_reviewer=false다.

## 계산과 보존

- 기존query벡터8개·405곡/810참조·모델계획/θ를재사용했다. 새모델/오디오추론·학습·참조추론·임계값보정0이다.
- 원래47개전체/점수/순위/수락을보존했다. 4최고점/4무작위·source당2개·중복0/재사용·변조거절을확인했다.
- 실제iframe·가창/재생안내·light/dark·375/1440px·console error0을Orca브라우저로확인했다.
  실제직접음성청취로정답을확정한것은아니다. 사용자검수용서버8773은유지한다.
- [MLflow run](http://127.0.0.1:5050/#/experiments/1/runs/a3425e4ab4f34e368a8da06cd4f52ec0), preparationTrace8+요약1/Issue1.
  검수전Dataset `d-cd88a6c145c9436787c0544afd9d3a00` 8행의expectations는모두비어있다.
- 부모14run/7Dataset/10Issue·원본2437/보호199SHA불변,기존Dataset행유지·재게시추가run/Dataset0을확인했다.
- 최초publisher에동일값의parentRunId키가중복됐고린트실패후명령이멈추지않아원본이게시됐다.
  최초게시코드는artifact에그대로보존했다. 저장된run/Dataset/Trace/Issue는수정하지않았다.
  현재코드는중복을제거하고기존게시artifact의producerSHA/입력manifest/run태그를검증해같은기록을재사용한다.
  수정코드와최초코드SHA/재게시0증거는063-publisher-maintenance.json과F백업에남긴다.
- F `F:\TrackSync\experiment-backups\20261125-000044-063` / 73SHA·SQLite integrityok/37runs.
  062원본/모델복원계보에연결했다. 최종코드/보고/bundle은close receipt에기록한다.
- service_approved/independent_evaluation=false,제품UI/API/DB/프론트·020/021은변경하지않았다.

다음064는사람봉인확인후별도SDD로진단한다. 봉인전에는모델결과를정답으로채우지않는다.
