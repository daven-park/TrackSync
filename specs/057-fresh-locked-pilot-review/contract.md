# 057 계약

## score-free source 선택

`pipeline.validation_sampling.SourceProposal`은video_id(11자),performer_id/channel_id(빈값금지),
hint_count(nonnegative),duration_seconds(finite>=80)를갖는frozen모델이다.
`select_fresh_sources(proposals, excluded_video_ids, excluded_performer_ids, count=2)`는유일videoID를검증하고
hint_count>=3·이전영상/performer제외후 SHA256(`57:`+video_id) 순서에서performer/channel중복없이선택한다.
count양의정수/부족후보/중복video는ValueError다. 이선택에는인식점수/라벨/오디오가없다.

## 발견과 packet

`scripts/discover_057.py`는고세구/아이네/징버거등이전유람과다른명시적performer의노래방/노래뱅
공개방송metadata만조회한다. metadata응답·실패·검색어·시각을새E발견폴더에보존하고기존발견자료를쓰지않는다.
실제채널/제목/설명에서performer근거를남기며mix/모음/합동/뮤직비디오·공연편집은방송대체로쓰지않는다.
원본영상은이전033/037/044/046/052의사용영상과겹치지않아야하며이전performer유람을제외한다.
제공자비공개/라이브중/방송1200초미만/단서3미만/가용성불명은제외한다. 완료된was_live VOD는허용한다.
performer명이channel에도명시되어야한다. 단서는동결catalog/provider의완전제목정확표기만사용한다.
다른방송은기존유람의`노래 | 제목`형식이없으므로새`public_timeline.timeline_candidates(video_id,text,duration,catalog)`를쓴다.
네이티브chapter또는공개상위댓글20개중명시적timestamp행을읽는다. 예측/정답은읽지않는다.
mm:ss/hh:mm:ss행의완전제목(공백을둔 -/–/—/| 구분의양쪽컴포넌트포함)을NFKC·구두점/공백정규화로만대조한다.
동일ID의동결provider alias제목도단서색인에포함할수있다. 부분문자열/번역·버전삭제는없다.
적어도3timestamp행/엄격한증가·유일시각/유효seconds·minutes/방송길이내이어야하며잘못된시각은ValueError다.
60~900초span·유일catalog ID만`TimelineCandidate(start,end,title,candidate_song_id)`로반환한다.
동명애매함/너무긴마지막span/아티스트이름과제목이서로다른ID를가리키는경우는제외한다.
원문text와comment ID·URL/조회시각·SHA를private에남긴다. 제목단서는사람정답이아니다.
동일영상의여러timeline은단서수가많은것,동점이면SHA57순서로선택한다. 이는metadata가용성기준이며query점수가아니다.

`scripts/prepare_057.py`는새root E:/TrackSync/experiments/review-057에score-free packet을만든다.
056 references.npz/405 catalog/checkpoint/float32·seed33·batch1/기존chunk20초를재사용하며
cosine고정threshold0.6007872819900513을새labels/추론전에봉인한다. 추가참조/모델학습은없다.
출처별exact단서가있는chapter를SHA57순서로3개,chapter중앙20초를선택한다.
다른3개는random.Random(`57:`+video_id)로전체방송의초단위시작을균일추출해기존선택과겹치지않게한다.
모두20초/비중복이고선정근거·공개제목은private에만보존한다. 단서/대조가실제가창/정답이라는뜻은아니다.
공개packet은source role=test,제목은새방송청취1..12,정답/점수없음이다.
protocol은role=locked_independent_pilot_preparation/labels_pending12/new_inferences0/service_approvedfalse,
probability_sampled=false/independence_attested=false/consumed=false를명시한다.
모든입력/원문/선정·코드·참조·모델SHA를잠그고재실행은동일값확인만한다. 변조는거절한다.

## 화면과 추적

기존blind_044_server를새root/loopback새port에실행한다. 원래052서버/판정/봉인은건드리지않는다.
053원래동결provider aliases만405 ID에검증해연결하고검색결과를자동정답으로저장하지않는다.
실제화면은0/12·봉인0을유지하고저장/봉인은synthetic packet복사본에서만검증한다.
공식iframe두개영상/375px양테마/console/검색을확인한다. 에이전트가음성을직접들었다고하지않는다.
실제사용자작업은12개(음성240초)의직접청취·노래/토크/목록밖/보류판정·봉인이다.
공개곡목/예측을정답으로대입하지않고모르면보류한다. 현재052의12개는다시검수하지않는다.

`scripts/log_057.py`는새미검수Dataset12개·빈expectations와준비run을만든다.
참조/정책SHA·부모056run을연결하되예측/평가수치/가짜정답은없다. 기존run/Dataset/Issue를보존한다.
재게시추가run/Dataset0을확인하고E/F source/artifact/온라인SQLite·모델계보·bundle을보존한다.
검수전모델추론/threshold변경/평가를멈추고사용자가봉인했다고알리면후속SDD에서검증한다.
