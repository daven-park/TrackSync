# 065 계약

discovery E:/TrackSync/experiments/discovery-065,plan root E:/TrackSync/experiments/review-065.
source064 coverage후보3과원문seal/SHA를검증한다. 곡은Dry Flower/Yuuri,오랜날오랜밤/AKMU,폰서트/10CM이다.
후속source선정은query점수/새reference embedding을읽지않는metadata-only작업이다.사람원문/기존catalog/score를수정하지않는다.

사전후보공식ATV: weERytKD1Sc(Dry Flower),G7TqsFwWTM0(Last Goodbye),txi3VEdStJ4(폰서트).
기존웹발견주소는검색단서이며Music player metadata로반드시재검증한다.
Apple known후보1191276302/1277571225는lookup하고Dry Flower는US/KR/JP song검색을보존한다.
검색어: dry flower yuuri,ドライフラワー 優里. 다른가수/Uru/JO YURI/영어ver/커버/라이브/기악은거절한다.
Music-only lookup과extractor를보존하며ATV·Provided to YouTube/Auto-generated·not_live/public·동일채널을확인한다.
동일AppletrackID의US/KR/JP metadata를lookup해제목/가수alias·album_key·duration차이max(3초,2%)를검증한다.
가수alias는Yuuri/優里,AKMU/악뮤,10CM/10cm의원문/공식metadata근거만사용한다.부분문자·발음유사매칭은금지한다.
영문/일문제목대응은동일AppleID locale및공식원곡표기근거를보존하며모델순위로gold를만들지않는다.
복수의동일원곡release가있으면Music album과같은스튜디오원본release/날짜·길이가맞는ID만선택하고불명확하면보류한다.
Music primarytitle/artist는동일ID locale집합에정확히있어야한다. display title은exactalias/정확중복title만허용한다.
source미검증/재생불가는held로남기고일반YouTube오디오/다른가수로대체하지않는다.

discover_065.py: discover(index) — 응답/request/status/시각/SHA·거절/실패·canonical후보를별도동결한다.
prepare_065.py: qualify(item), prepare(root), verify(root).
sameproviderID가기존405에있으면existing으로분리하고새ID를추가하지않는다.
qualified new ID만catalog_candidate/2개20초fixed_reference_windows로잠근다. 새조건은405+N곡,810+2N행(N<=3)이다.
모델/참조810/θ0.5815728306770325를복사하고점수/정답을소비한개발실험임을명시한다. 본스펙의embedding0이다.
후속066에서만실제source추론·참조결합/사후8query비교를수행한다. 065에서는queryscore를읽지않는다。

log_065.py는metadata/identity계보·추론전계획Trace/Issue를새run에기록한다. 새Dataset0/모델추론0/사람정답0이다.
부모16run/9Dataset/12Issue·원본/보호199SHA/기존gold/pending불변·재게시0·E/F onlineSQLite/artifactSHA·최종bundle을검증한다.

## metadata 준비와 실제 오디오 접근의 구분

056/059의기존승인Music실험도비로그인Music player 응답은UNPLAYABLE/Premium이었지만,
동일Music공식ATV ID의공개metadata를검증하고music_url로표준무인증수집을시도했다.
065도같은기준이다. player 응답/status/reason을숨기지않고기록하며 metadata ready는오디오접근성공이아니다.
066의실제music_url 수집이실패하면해당시도/조건을보류한다. 인증우회/다른YouTube영상/커버소스대체는하지않는다.
source조건은Music ATV/공식유통/Apple동일ID metadata/public extractor이고,
audio_access_status=unverified로065계획을잠근다. 실제embedding성공/실패는066에별도로남긴다.
