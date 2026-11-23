# 046 계약

## 순수 선정 단서

`pipeline/catalog_sampling.py::catalog_chapter_hints(chapters:Sequence[ReviewChapter],catalog:Sequence[CatalogEntry],*,allow_unmarked:bool=False)->list[CatalogChapterHint]`.
`CatalogChapterHint`: frozen/extra forbid, video_id:str, source_chapter_index:int, song_id:str, start:float,end:float, format:HintFormat.
`HintFormat`은 StrEnum(marked/unmarked). 각 ReviewChapter의 title에서 🎤 뒤 텍스트를 가져온다.
allow_unmarked=True일때만🎤없는챕터전체도허용하되♬/🎵/🎧/파이프문자포함은배제한다.
공백으로 둘러싼 `-`/`–`/`—`로 분리한 정확히2개 필드를
제목/가수 또는 가수/제목 순으로 대조한다. 각 필드는 NFKC/casefold/공백·구두점 제거만 한다.
60초미만·허용하지않은무표식·형식불일치·유일하지않은곡ID는 제외한다. 정렬은 video_id/start/chapter_index,
한 영상의 같은song_id는 먼저나온챕터만 남긴다. 원래 입력/카탈로그를 변경하지 않는다. 단서는 정답/예측이 아니다.

## 실자료 준비

`scripts/prepare_046.py --stage discover|packet --root E:/TrackSync/experiments/review-046`.
discover는 YouTube 채널 UCNeOSEW0pgQE0Pr6IbjI63A 최신360개 목록과
제목에 `노래방|콘서트|노래|신청곡|팝송|커버|카라오케`가 있는 첫24개 미사용영상 metadata를 저장한다.
metadata응답당timeout45초/동시3개로한명령의최대대기예산을10분미만으로제한한다.
033 manifest/037 config/044 packet의 video ID는 제외한다. 응답은 yt-dlp 선정필드 snapshot이며 API원문전체와같다고하지않는다.
모든 결과·실패/버전/취득시각/URL을 private에 저장하고 discovery-manifest로 SHA를 고정한다.
이미 있는 discovery는 해시검증 재사용한다. 부분실패는 기록하고 packet은 두 eligible 방송이 없으면 거절한다.

packet은045 inputs/packet.json의405곡을 그대로 쓰고 raw reference checksum도 계보로 기록한다.
음악관련제목으로선정된방송에allow_unmarked=True를적용하고단서3개이상 첫2방송을 calibration/test로 지정한다.
각방송의단서는 SHA256(`46:video_id:source_chapter_index`)순서앞3곡,
각공개챕터중앙20초를쓴다. 전역표본은기존audit_windows seed46부터145까지 2창을생성해단서/서로중복이없는첫seed를쓴다.
영상/창/단서수가부족하면거절하며목록추가/alias추정/기존영상재사용으로메우지않는다.

공개 review-data.json은 기존 ReviewPacket/PacketPayload/ReviewChapter 형식이다.
ReviewChapter title은 `짧은 청취 01`같은중립이름이며expected ID/점수/공개챕터곡명은없다.
private metadata/selection/discovery/준비코드와 protocol.json/review-data.json을 packet-manifest.json으로 고정한다.
verify_packet/BlindStore/status_044.py를 별도 root로 재사용한다. 기존 schema_version=44는 저장 형식 버전으로 유지한다.
044 HTML은 그대로 사용하며 내보낸파일명의044도 기존형식표시다. 실제packet SHA와root로자료를구분한다.

### 보조 채널 조사

첫채널의두방송이부족할때만 `--stage fallback --parent <이전root>`를쓴다.
이전manifest의응답SHA를검증하고새root에보존한다. 순서대로
`고세구 노래방 다시보기 풀버전`, `아이네 노래방 다시보기 풀버전`, `징버거 노래방 다시보기 풀버전`
각YouTube검색첫8결과를고정한다. 세검색은90초timeout/동시3, metadata는45초/동시3으로쪼개10분미만예산으로실행한다.
검색raw응답/시각/실패·중복제외를보존한다. 기존조사ID/금지ID/원래채널재등장은제외한다.
기존1차후보뒤에검색순서대로결과를합치고같은엄격제목/가수조건으로첫2eligible방송을선정한다.
새로선정된방송이모델학습에없었음을증명하지않으며공개metadata선정은대표표본이아니다.
이범위에서도두eligible방송을확보하지못하면새packet/성능/가짜정답을만들지않고조사결과로멈춘다.

## 화면/HTTP 재사용

`scripts/blind_044_server.py --root E:/TrackSync/experiments/review-046 --port 8768`.
044의 기존 GET/POST/loopback·Origin·저장·fsync·idempotency·봉인 계약을 그대로 따른다. 앱 REST/API/ERD 변경 없음.
페이지 http://localhost:8768/의 기존 로딩·빈·에러·정상·완료/iframe/테마/375px를 확인한다.
실제자료에는에이전트판정을저장하지않고 HTTP 저장/재시작/봉인은 synthetic임시packet에서 기존 정식 e2e를 실행한다.
공개 API로 private/discovery/hints 파일을 노출하지 않는다. 사용자가 public 영상의 원래챕터를 보는것까지차단하지는않는다.

## 기록과 멈출 지점

`scripts/log_046.py`: 045를부모로새준비run,10행미검수Dataset(expectations없음),10개collection_preparation Trace.
신규추론0/정확도없음/synthetic=false/eligible_for_independent_test=false를표시한다.
eligible이false인이유는아직청취·봉인이없고다음조건잠금이필요하기때문이다.
동일manifest게시재실행은기존run을재사용하고같은이름의다른실험을덮지않는다. 실제추론시간으로trace길이를표시하지않는다.
045/044원본불변과E/F SHA백업을검증하고 USER_ACTIONS/HANDOFF에새청취5창/봉인만요청한다.
후속은봉인상태만확인→calibration만읽기→raw규칙/평가조건동결→test1회다.
test정답을lock전에읽거나045의거절규칙을test결과에맞춰다시튜닝하지않는다.

## 최종 수집 모드: 보정용 재사용 + 새 독립test

위초기두새방송모드의부족결과와모든응답을보존한다. 최종실행은
`--stage test-packet --parent E:/TrackSync/experiments/review-046-attempt-3`다.
이전discovery응답SHA를검증·별도root에복사하고현코드/원래입력계보로새manifest를만든다.
후보순서상첫eligible방송을test로지정하고같은3단서+2전역/20초규칙으로새5창/100초를동결한다.
공개packet에는test영상1개만있고기존6개보정라벨은넣지않는다.
원래045 inputs/calibration.json·원래packet·calibration-results.json과SHA를private/calibration-lineage.json에참조하고
원본라벨bytes를private/reused-calibration.json으로복사한다. 원래packet SHA/검수자/선언을바꾸지않는다.
이자료는이미점수를본보정/개발자료로명시하며045 test는복사/참조하지않는다.
과거configuration lock은이번새test의조건잠금이아니다. 새평가스펙에서해석/운영점조건을고정해야한다.
045보정실패(overlap/reject_all)를숨기지않고새test결과를보고조건을다시고르지않는다.

최종화면은5개/100초,최종준비Dataset도5행/expectations0/Trace5개다.
초기10개/200초설명과두새방송모드는실패조사이력이며실제검수묶음의크기로표현하지않는다.
status_044.py가새packet의calibration0/test5를표시하는것은정상이다. 별도로재사용하는045 calibration6과혼동하지않는다.
