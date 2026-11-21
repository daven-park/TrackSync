# 039 계약

## 순수 metadata

src/setlister/pipeline/review_catalog.py:
- StoreCountry US/KR/JP. CatalogQuery(term strip1~120, country=US), CatalogSelection(itunes_track_id positive,country=US).
  frozen/extra forbid; 검색어 제어문자는 거절한다.
- ReviewSong: song_id, title/artist strip nonempty, album, itunes_track_id positive, duration_seconds finite positive,
  country, has_preview. metadata만 보존한다.
- CatalogAddition: schema_version39, provider=itunes, reference_state=registration_pending, song,
  base_packet_sha256/source_response_sha256(64hex), added_at aware datetime, actor=local_operator.
- song_from_track(track,country), existing_song_id(track_id,base,additions), catalog_version(base_sha,additions).
  기존 catalog ID가 s015 같은 별칭이어도 itunes_track_id로 찾는다. 추가 record는 불변/append-only다.

src/setlister/catalog/itunes.py의 search_tracks(term,country=US)는 media=music/entity=song/limit20을 사용한다.
기존 interval3초 및 typed parsing/error 동작을 재사용한다. 순서/다른 앨범을 자동으로 정답 선별하지 않는다.

## 실험 서버 API

localhost8765와127 loopback만 기존처럼 사용한다. 추가 경로도 다른 Origin/다른 포트 POST는403.
- GET /api/catalog/search?q=<term>&country=US →200 {query,country,results:[{song,existing_song_id,original_catalog_match}]}.
  검색어/국가/중복 query key/알 수 없는 key400. provider 실패502, 결과 없음200 results[].
- POST /api/catalog/add JSON {itunes_track_id:1546433632,country:US} →200
  {song_id,entry,added,catalog_version,reference_state}. body1~64KiB/JSON/extra forbid.
  새 곡은 서버 lookup 일치 확인 후 기록한다. 기존 ID는 added=false와 그 기존 ID를 반환한다.
  입력400, provider에 없는 ID404, provider 장애502, 저장 실패500이다. 임의 metadata를 body로 받지 않는다.
- 기존 POST /api/review의 correct는 합쳐진 known ID 목록을 허용한다. confirm은 기존 표시된 model suggestion에만 허용한다.
- GET /api/state,/api/export는 catalog를 base+추가 view로 반환하며 catalog_additions/current_catalog_version/
  inference_catalog_size(400)/reference_registration_pending을 함께 제공한다. 원본 config.catalog400은 수정하지 않는다.

scripts/review_catalog_039.py가 provider 직렬 요청·응답 receipt·lookup/중복·append/fsync를 맡는다.
metadata 읽기/판정 저장을 느린 외부 요청 동안 막지 않는다. 동시 동일 ID 추가는 한 번만 보존한다.
catalog-additions.jsonl과 receipts/catalog-http/{response_sha}.body·요청별 receipt를 E: 기존 review root에 둔다.
provider response는 공개 metadata bytes이며 preview audio는 다운로드하지 않는다.
검색 cache는600초, 동일 query/country에만 적용하고 오류를 empty로 cache하지 않는다.

## 화면

기존 ‘다른 곡이에요/곡을 알아요’ chooser에 온라인 검색 버튼과 국가 선택을 둔다.
같은 검색어로 지역 목록과 온라인을 검색하고 결과 제목·가수·앨범·길이를 표시한다.
기존 곡이면 ‘이 곡으로 저장’, 새 곡이면 ‘추가하고 이 곡으로 저장’이다.
새 곡은 ‘자동 인식 반영 대기’로 보인다. 프리뷰 없음을 숨기지 않으며 metadata만 있어도 교정에 사용할 수 있다.
검색/추가 중 버튼을 비활성화하고 이전/취소된 검색 응답이 현재 결과를 덮지 않는다.
추가 성공 후 판정 실패 시 추가된 곡은 유지하며 실패를 안내한다. 다른 구간/재시작 뒤에도 추가 곡을 선택할 수 있다.
player iframe/재생 위치는 검색 중 교체하지 않는다. 라이트/다크375px 확인.

## 계보

schema_version37 review export와 ReviewAction은 그대로 유지한다. 새로운 metadata record만39다.
action artifact/export에 추가 목록/current catalog version 및 각 target의 original_catalog_match를 붙인다.
native feedback은 실제 HUMAN·합성 CODE 구분을 유지한다. 원래 추론은400곡이며 새 곡 추가로 과거 score/threshold를 바꾸지 않는다.
assist_037.py --stage log에도 확장 metadata를 포함하되 config/원래 inference catalog는 그대로다.
MLflow 장애는 로컬 metadata/action 저장을 취소하지 않고 sync 재시도 상태로 기록한다.

근거: https://performance-partners.apple.com/search-api
