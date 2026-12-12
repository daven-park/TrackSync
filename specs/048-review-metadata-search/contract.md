# 048 계약

## 순수 검색

`setlister.pipeline.review_search.search_review_catalog(catalog: Sequence[CatalogEntry], query: str, limit: int = 60) -> ReviewSearchResult`

검색용 NFKC/casefold → NFKD 결합기호 제거 → NFC(한글 재조합) → 구두점/밑줄을 공백으로 바꾼다.
쿼리의 모든 단어가 제목+가수의 단어 중 하나의 부분 문자열이면 text다. 단어 순서는 무관하다.
일치하지 않은 쿼리 단어가 정확히 하나일 때만 ASCII 영문 4자 이상 단어의 한 글자 삽입/삭제/대체를 허용해 spelling으로 표시한다.
다른 단어는 정확 부분 문자열이어야 한다. 번역/음역/전치 오타/버전 제거는 하지 않는다.
동일 제목의 다른 가수/버전은 별도 후보다. text 우선, 각 종류 안에서는 원래 packet 순서다.
공백만 검색하면 첫60개, 구두점만 있으면 결과0개다. query200자 초과와 limit1~60 밖은 ValueError다.

## 로컬 GET /api/catalog-search?q=...

포트8768의 기존 로컬 도구. q 하나만 허용(생략시 빈검색), 다른 파라미터/중복q는422다.
읽기 전용이고 오직 해당 packet catalog를 사용한다. 앱 DB/ERD/ReviewDocument/schema44와 기존 POST는 그대로다.

```json
{"query":"senorita","total":1,"metadata_only":true,"matches":[{"song_id":"it1646729872","title":"Señorita","artist":"Shawn Mendes & Camila Cabello","match_kind":"text"}]}
```

query:string, total:전체 후보수(int), metadata_only:항상true, matches:최대60 배열.
각 항목 song_id/title/artist:string, match_kind:`text` 또는 `spelling`.
반환 목록은 모델 추천/신뢰도/정답이 아니다. 숫자 score/rank/expected ID 필드는 없다.
200 성공, 422 `{"detail":"검색어는 200자 이내로 입력해 주세요."}` 또는
`{"detail":"검색어 q 하나만 사용할 수 있어요."}`, 403 기존 로컬Host 오류, 404 비공개 경로.

## 화면 scripts/blind_044.html

| 상태 | 표시 |
|---|---|
| loading | 목록에서 찾고 있어요… |
| empty | 목록에서 찾지 못했어요. 표기를 바꾸거나 직접 입력·곡명 모름으로 남겨 주세요. |
| error | 검색 연결에 실패했어요. 다시 검색해 주세요. |
| normal | N곡 중 최대60곡 · 직접 선택 안내, spelling에 `철자 유사` |

검색중 선택 ID를 비우고 응답은 자동 선택하지 않는다. 저장된 과거 ID를 화면 복원할 때만 그대로 보여준다.
검색 변경/항목 이동/대상 전환으로 오래된 비동기 응답이 현재 항목을 덮지 못한다.
직접 입력은 `목록에서 못 찾음 · 직접 입력`으로 표시한다. 제목/가수 입력에 따라 동일 metadata 검색을 하고
`이 곡 선택`을 눌렀을 때만 catalog_song + 명시적 song_id로 전환한다. 입력만으로 선언/라벨/봉인을 바꾸지 않는다.
검색 실패만으로 실제 카탈로그 부재가 증명되지 않는다고 안내한다.
화면 하단의 모델 곡명 제안 미노출 문구는 사용자가 입력한 텍스트 검색과 구분한다.
모든 저장은 기존 청취 확인/저장 버튼을 그대로 거친다. 검증은 합성 packet에서만 쓰며 실제 라벨은 읽기 전용이다.
