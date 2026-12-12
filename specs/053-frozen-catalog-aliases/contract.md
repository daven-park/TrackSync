# 053 계약

`review_search.ReviewSearchAlias`는 frozen/extra forbid이며 song_id/title/artist는 공백제거 후 최소1자다.
`search_review_catalog(catalog,query,limit=60,*,aliases:Sequence[ReviewSearchAlias]=())`.
별칭을 같은ID의 canonical 검색 단어에 보충한다. 없는ID면 ValueError `검색 별칭에 목록 밖 곡이 있어요.`.
검색 결과 JSON과 canonicaltitle/artist·ID는048과 같다. 같은ID 별칭이 여러개여도 결과는한개다.
기존 text우선/영문한글자 spelling/최대60/검색어200자/metadata_only=true를 유지한다.

`scripts/review_aliases_053.py prepare(root,reference_plan)`는 검증한 packet을읽고
ready인 row의 song_id와 catalog의 itunes_track_id, row.itunes_track_id, provider_metadata.trackId가
정확히같을때만 provider trackName/artistName을별칭으로쓴다. row.catalog_entry도canonical entry와동일해야한다.
모든catalog에같이적용하고 변경없는표기는추가하지않는다. 제공자필드없는항목은제외사유를남긴다.
잘못된ID·중복planID·외부ID·빈표기는거절한다. 특정clip단서/점수/라벨을읽지않는다.

세sidecar는새로만쓴다: catalog-search-aliases.json(schema1/packetSHA/aliases),
catalog-search-source.json(원문plan복사), catalog-search-manifest.json(packetSHA/filesSHA/producerSHA/출처/건수/제외).
재실행은source/producer/packet/sidecar SHA가같으면재사용하고다르면거절한다. 기존packet-manifest는수정하지않는다.

`load_aliases(root,packet)`는 sidecar둘다없으면빈목록, 일부만있거나SHA/packet/ID가다르면시작거절한다.
실행시원래외부경로를재조회하지않고동결source복사의SHA를확인한다.
blind044서버가시작할때읽으며 API GET /api/catalog-search는aliases인수를추가전달한다.
응답필드/HTTP상태코드/보안/저장·봉인/수동선택은변하지않는다. alias파일HTTP노출은404다.

실자료root는052,actual8770은이태스크가띄운서버만재시작한다. 기존8765/8768/5050서버를멈추지않는다.
실제root저장/청취확인checkbox/봉인금지. Node DOM4개·별도synthetic e2e·Orca375px/양theme/console를확인한다.
원본packet/라벨/부모MLflow run·Dataset·Issue는그대로다. 검색metadata증거는E/F sidecar/원문/source/log/Gitbundle로보존한다.
새MLflow 성능run/Dataset/추론은만들지않는다. 052 MLflow에보존된이전UI/server code는당시준비조건의기록으로유지한다.
완료후사용자가052의12개(음성240초)를듣고봉인하기전보정/평가는멈춘다.
