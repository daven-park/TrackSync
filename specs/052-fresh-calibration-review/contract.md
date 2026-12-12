# 052 계약

## metadata 단서

`setlister.pipeline.calibration_sampling.catalog_title_hints(chapters:Sequence[ReviewChapter],catalog:Sequence[CatalogEntry])->list[CatalogTitleHint]`
chapter prefix는마지막`|`앞이고`노래`가있으며`깎`이없어야한다. duration>=60초만쓴다.
마지막` - `앞을제목컴포넌트로보고NFKC/casefold/구두점·공백제거로catalog title과전체대조한다.
괄호안의명시적대체제목도대조하되feat/ver/live/remix/cover표기는대체제목으로쓰지않는다.
후보ID가유일할때만hint를만들고동일제목여러ID는선택하지않는다. title부분문자열/fuzzy오타교정/번역/버전제거는하지않는다.
hint는video_id/chapter_index/candidate_song_id/public_title을가지며정답/예측값이아니다.

## scripts/prepare_052.py

root E:/TrackSync/experiments/review-052,발견입력은046의원본*-metadata.json과동결review-data catalog다.
원본모든metadata SHA와새packet/선정code SHA를보존한다. 중복video metadata는chapter가더충실한것을우선하고
동률은SHA/경로의안정순서로결정한다. 점수/오디오/ReviewDocument/모델출력을읽지않는다.
금지영상은spike017manifest 및044/046 packet videos의합집합이다. 영상ID11자형식/유효기간·chapter를검증한다.
hint>=2인새영상3개를seed52 hash순으로고르고각각hint2개를같은seedhash순으로고른다.
hint창은chapter중앙20초,대조2창은seed52 고정uniform 정수초grid에서선택한다. 같은영상내20초창끼리겹치지않는다.
균일대조가실제negative라는뜻은아니다. 모든내용의정체는사람검수전미확정이다.

ReviewPacket(schema1/기존044호환)/protocol.json/packet-manifest.json과private metadata/selection을만든다.
public chapters.title은`보정 청취 N`으로표시하고예상곡/점수/단서분류를노출하지않는다.
PacketVideo.assigned_split은모두calibration,synthetic=false,기존catalog405/IDs 그대로다.
private단서의candidate ID는기록만하고ReviewDocument/expected ID/자동라벨을생성하지않는다.
재실행은전체입력/packet SHA를확인해재사용하고변조면거절한다. 파일은새로만쓰고원본을덮지않는다.

## scripts/blind_044.html

all-calibration packet에는`보정 전용 자료`와`서비스 정확도를 판정하는 테스트가 아니에요`를표시한다.
합성QA banner와구별한다. 다른packet은기존흐름을유지한다. 단서·예상곡/점수는보여주지않는다.
현재048검색/명시ID선택/직접입력/오류·재시도/iframe/저장·봉인과schema44를유지한다.
all-calibration은영상role로만판정하고미검수데이터를자동저장하지않는다.

## 검증과 멈출 지점

실제검수서버는localhost8770(사용중이면비어있는새포트),기존8768/8765/5050은멈추지않는다.
실제root에서사람판정/확인checkbox/저장·봉인을하지않는다. 저장테스트는synthetic 별도root에서만한다.
private경로404/Host방어를유지한다. iframe3개및375px/라이트·다크/콘솔을확인한다.
새run은collection_preparation/labels_pending/zero_inference로만연결가능하며정답Dataset/성능게시를하지않는다.
F에는새packet/전체발견metadata·선정/소스/검증·bundle을보존하고기존모델/실험백업계보는유지한다.
준비완료후이12개새청취와봉인만사용자에게요청하고멈춘다. 이후임베딩/보정은봉인확인후별도스펙이다.
이source들은향후독립test에서제외하며051게이트는calibration역할로통과시키지않는다.
