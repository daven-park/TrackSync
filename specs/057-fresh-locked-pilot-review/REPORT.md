# 057 새 방송의 고정 조건 파일럿 검수 준비

056참조실험을완료한뒤,사용자의기존새공개방송선정·직접검수·자동진행지시에따라검수준비까지이어갔다.
새화면은 [localhost:8772](http://localhost:8772/),작업안내는 [USER_ACTIONS.md](USER_ACTIONS.md)다.
기존052의12개를다시검수하지않는다. 새12개(20초×12=음성240초)는모두검수전이다.

## 고정한 조건

| 항목 | 값 |
|---|---|
| 참조 | 056의6곡Music조건,405 IDs/810벡터 |
| 참조SHA | 065843a0ca65e3193a80dd61090c10a4a0d7ca2378569cd4dabfa6a4d9cf47d8 |
| 모델 | 같은CLEWS DVI best/float32/seed33/batch1 |
| 수락정책 | L2 cosine ≥0.6007872819900513 |
| 정책선택근거 | 사용자의채움확대/정밀도95%목표와기존frontier규칙의056선택값 |
| 새자료 | 2방송/서로다른metadata상host2명,12×20초 |
| 선정 | 방송마다완전공개제목단서3개+전체길이균일대조3개,seed57,비중복 |
| 실제정답/봉인 | 0/0,사용자직접청취대기 |
| 새인식추론/학습 | 0/0 |

정책·참조·모델·원문metadata/코드SHA를새정답과query추론전에고정했다.
packet SHA: 1bf1c5c123edce4044e92f5bf9c440ccb4629609d8adf2ebf4c25afb266a2bf6.
root: E:/TrackSync/experiments/review-057. 기존056/054/052의결과·라벨·벡터를덮어쓰지않았다.

## 새 source

| 공개방송 | metadata상host / channel | 이전사용영상과겹침 |
|---|---|---|
| [20230607 왕노래뱅(114곡)](https://www.youtube.com/watch?v=t50EBm8giwk) | 고세구 / UCc4qGj6d8LBXW2qZ9GZQWqQ | 없음 |
| [20251119 2부 노래뱅 포함 다시보기](https://www.youtube.com/watch?v=U4OU2POzsdA) | 아이네 / UCBF6nBTgFN_xzrLMF9eiRhw | 없음 |

이전유람channel/performer와분리했다. 서로다른host명은공개channel·제목근거이며음성동일성/전체합방출연자를
직접청취해확정한것은아니다. 두번째방송은다른콘텐츠도포함하며균일대조는그전체방송에서고른다.
public/재생가능metadata·종료된VOD(not_live/was_live)만허용했다. live중/미확인/편집모음/채널host불일치를제외했다.

기존발견metadata115개에서이전사용영상을제외하면적합새자료가없어새metadata를발견했다.
검색어에타임라인을붙인경우짧은클립/일반노래가나와제외했고다시보기검색으로원문을추가했다.
새채널들은nativechapter가없어상위공개댓글20개의명시적시간행을읽었다.
시간증가/중복/범위·완전제목/유일catalogID만통과한단서수를기준으로timeline을선택했다.
부분문자열·번역/버전삭제는없다. 같은provider ID의원래동결표기만색인에추가했고405곡을확대하지않았다.
공개단서·곡목·선정창의종류는private에보존하며화면에는정답으로내보내지않는다.

## 확인한 것

- source분리7 unit,공개시간/완전제목9 unit. 부족/중복ID·이전performer/channel·애매함/잘못된시각을거절한다.
- 합성packet: 두source/12창/240초/6단서+6균일·비중복/405ID·810참조·role test/미검수/재실행불변/변조거절.
- 실제packet: source2/12창·고정조건·새인식추론0. provider별칭55개를같은405 ID에연결했다.
- Orca: 두YouTubeiframe ready,각2초무음재생이종료됨을확인했다. 음성을직접들어정답을확정한것은아니다.
  375px밝은/어두운화면을실제이미지로확인했고가로넘침false/console0이었다.
  마지막은desktop·밝은화면·첫항목/음소거해제로돌려두었다.
- 실제GET검색에서踊り子가canonical odoriko ID로검색됨을확인했다. 기존DOM검사4 passed.
- 실제쓰기0: synthetic복사본에서만HTTP저장1·미완료봉인422를검증했고실제130파일/0검수/0봉인을유지했다.
- MLflow: 새미검수Dataset12개/빈expectations0·준비Trace12이며예측/정답·성능평가를만들지않았다.
  [준비run](http://127.0.0.1:5050/#/experiments/1/runs/d1772b6cf27644ed8b1b428db2eb02c2),
  Dataset d-10859fbe26e24f0d8acc08c8060aee83.
- backend최종수치·F SHA/SQLite/bundle·부모보존검사는 .agent-reports/057.md에원문으로보존한다.

부모8run/5Dataset/5Issue·보호199/원본733파일불변과재게시추가run/Dataset0을확인했다.
원래dataset DB행도전부유지했다. 새미검수추가만있다: evaluation_datasets20→21,
records343→355,tags270→285,기본datasets4→4.
F:/TrackSync/experiment-backups/20261124-155422-057에서279파일SHA·온라인SQLite integrity=ok/전체31run을확인했다.
원래056→이전모델/원본복원계보위에057준비자료를보존했다. 최종코드·보고·repository bundle은종료보고서에추가한다.

## 해석 한계와 멈출 지점

source role=test는기존보정자료와새라벨/새query를분리하는잠금파일럿용이다.
catalog단서로표집한작은두방송은운영확률표본이아니고case12개가독립방송12개인것도아니다.
probability_sampled=false/independence_attested=false/service_approved=false를유지한다.
직접청취·봉인전에는임베딩/점수/평가를실행하지않는다. 공개chapter/댓글·모델추측으로정답을채우지않는다.
봉인후에도051게이트의통계·독립성조건을따로검증한다. 이12개만으로95%목표달성이라고표시하지않는다.
운영SEG전체·다른모든performer·정밀도보증·020/021은아직검증/구현하지않았다.
