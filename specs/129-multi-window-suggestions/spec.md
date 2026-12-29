---
id: "129"
title: Dev 곡명 추천 정확도 — 트랙 앞 2분 여러 창 비교, "확신 낮음" 0.75, 검증된 비교 목록(clews-129)
status: In Progress
milestone: Post-MVP
domains: [ML, UI]
prd: [FR-15, NFR-10]
depends_on: ["128"]
---

# 129 — 트랙 앞 2분 여러 창 비교와 검증된 비교 목록

브랜치 `feature/song-suggestions`. Dev 한정(운영 `production` 가지는 바꾸지 않는다). 측정 근거는 노션
"Dev 곡명 추천 실전 점검" 9~13절.

## 배경

- 서비스는 트랙마다 **시작 20초 창 하나**만 비교한다(`recognition/candidates.py` `_select_window` → `SongRanker.rank(audio, start)`,
  `clews.py`가 `RECOGNITION_WINDOW_SECONDS` 20초를 자른다). 미리듣기는 보통 후렴 근처인데 트랙 시작은 전주·1절이라,
  목록에 있는 곡도 놓친다(0+0: 시작 20초 0.22, 공연 중 후렴 0.98).
- 로컬 측정(방송 2편, 목록에 있는 곡 33곡, 재작성 목록 기준):

| 방식 | 1위 적중 | 0.70 정답/오답 | 0.75 정답/오답 |
|---|---|---|---|
| 지금(시작 20초) | 17/33 | 19/2 | 18/0 |
| 앞 2분, 20초 간격, 최고값 | 31/33 | 40/3 | **37/0** |

  창 끝을 다음 트랙 시작이 아니라 **트랙 자체 끝**으로 제한해도(2024-09-18) 1위 20 → 19/21, 0.75 기준 21/0으로 같다.
- 비교 목록 `clews-127`(478곡)에는 셋리스트를 잘못 읽어 들어간 엉뚱한 곡이 있다(가수명을 제목으로 검색, 가수 확인 없음).
  셋리스트 형식 구분·한국 상점 가수 확인으로 다시 만들고(12절), 제목만으로 고른 59곡을 원래 방송 오디오로 검증해
  11곡을 바로잡은(13절) 목록이 `clews-verified`(517곡)다. 이것을 `clews-129`라는 이름으로 Dev에 넣는다.
  목록을 만드는 도구(해석기·오디오 검증)를 저장소 코드로 옮기는 일은 130에서 한다.
- "확신 낮음" 기준은 지금 0.70이다(128). 여러 창을 보면 오답 점수도 올라 0.70에서 오답 3개가 "확신 높음"으로 나온다.

## 사용자 결정 (2026-12-29)

- 범위: 129는 서비스(여러 창 비교·기준·번들 Dev 반영), 130은 목록 도구.
- 창 범위: 트랙 시작부터 **min(트랙 끝, 2분)**까지. 끝 시각이 없으면 2분.
- "확신 낮음" 기준 0.70 → **0.75**.

## 사용자 스토리

- 방송 결과를 정리하는 사람으로서, 곡 후보 추천이 노래의 앞부분만이 아니라 후렴까지 보고 정해지길 원한다. 목록에 있는 곡을 더 많이 맞히기 때문이다.
- 같은 사람으로서, "확신 높음"으로 표시된 추천은 거의 틀리지 않길 원한다.

## 요구사항

- R1. 추천 대상 트랙마다 트랙 시작부터 0·20·40·60·80·100초 위치의 20초 창을 비교한다. 창은 트랙 끝(없으면 2분)과
  그 오디오 조각의 끝을 넘지 않는다. 첫 창(0초)은 지금과 같은 조건으로 항상 쓴다.
- R2. 곡 점수는 창별 점수의 최고값이고, 상위 `top_k`곡을 점수 내림차순(같으면 song_id 오름차순)으로 저장한다.
- R3. 한 창이라도 예외가 나면 그 트랙은 실패(`failed`)로 세고 저장하지 않는다. 모든 창이 빈 결과면 `empty`. MLflow `window_seconds`는 창 호출마다 한 값이고, MLflow 기록은 "시도한 트랙마다 창 1~6개"를 정상으로 본다(R8).
- R4. API `lowConfidence`는 점수 < 0.75일 때 true다.
- R5. 서비스는 `clews-129` 번들(069와 references.npz·catalog.json만 다름)의 해시를 고정하고, MLflow catalog 해시를 그 값으로 기록한다.
- R6. Dev 릴리스는 `clews-129` → `clews-127` → `clews-069` 순으로 처음 있는 번들을 붙인다. 설치 스크립트는 `clews-129` 이름을 받는다.
- R8. MLflow 창 시간 기록(`recognition.window_seconds.*`)은 창 수가 `시도 트랙 수 ≤ 창 수 ≤ 6 × 시도 트랙 수`(시도 = ranked + empty + failed)이면 기록하고, 벗어나면 `inconsistent`로 뺀다. (2026-12-30 Dev 첫 분석에서 옛 규칙 "창 수 = 시도 트랙 수" 때문에 기록이 빠져 더함.)
- R7. Dev에 설치·릴리스하고 새 분석 1건으로 확인한다. 롤백은 `clews-129`를 `clews-129.off`로 바꾸고 다시 릴리스(127로 돌아감).
  여러 창 비교 코드 자체의 롤백은 이전 릴리스로 되돌리는 것이다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 끝 시각 300초 뒤인 트랙과 그 시작을 덮는 600초 조각, When 추천, Then ranker가 조각 안 offset `t, t+20, …, t+100`으로 6번 불린다 | R1 | unit |
| AC-2 | Given 트랙 길이 70초, When 추천, Then offset 0·20·40초 3번. 길이 15초면 0초 1번. 끝 시각 None이면 6번 | R1 | unit |
| AC-3 | Given 트랙 시작이 두 조각의 겹침 구간에 있음, When 추천, Then 끝이 더 늦은 조각을 쓰고 창이 그 조각 끝을 넘지 않는다. 시작 20초를 담는 조각이 없으면 `no_window` | R1 | unit |
| AC-4 | Given 창마다 다른 Top 3, When 합침, Then 곡별 최고 점수로 정렬된 상위 `top_k`가 저장된다(같은 점수는 song_id 순, 같은 곡은 한 번) | R2 | unit |
| AC-5 | Given 두 번째 창에서 예외, When 추천, Then 그 트랙은 `failed`, 저장 없음, 이후 창은 불리지 않고 `window_seconds`에 호출 2개가 남는다. 모든 창이 []면 `empty`, 일부만 []면 나머지로 저장 | R3 | unit |
| AC-6 | Given 점수 0.74 / 0.75, When API 응답, Then `lowConfidence` true / false. `SUGGESTION_CONFIDENCE == 0.75`, `THRESHOLD`는 그대로 | R4 | unit |
| AC-7 | Given `.../clews-129`, When `verify_named_bundle`·`bundle_catalog_sha256`, Then 129 표로 검사하고 catalog 해시 `29ab684a…`를 돌려준다 | R5 | unit |
| AC-8 | Given 상태 디렉터리에 번들 조합, When 릴리스 오버레이 계산·설치, Then 129 우선·127 대체·069 대체·OFF, `clews-129` 설치 이름을 받는다 | R6 | integration |
| AC-9 | 백엔드 전체 테스트 통과, 커버리지 100% | R1~R6, R8 | unit |
| AC-10 | Given 로컬 `clews-129`, When 실제 로더(`load_suggest_ranker`)와 129 추천 코드로 2024-09-18 트랙 120개를 돌림, Then 1위 19/21, 0.75 기준 정답 21 / 오답 0(13절 측정과 같음) | R1~R5 | 수동 |
| AC-12 | Given 시도 트랙 2개(ranked 1, empty 1), When 창 시간 2개·4개·12개, Then p50·p95·max·sum 기록. 창 1개(<2)·13개(>12)면 `recognition.window = inconsistent`이고 counts 값은 그대로. `()`는 그대로 `inconsistent` | R8 | unit |
| AC-11 | Given Dev에 129 설치·릴리스, When 새 분석 1건, Then 런타임 `ready`, 추천 저장, MLflow `recognition.catalog_sha256 = 29ab684a…`, `window_seconds` 개수 ≥ 추천 트랙 수, 분석 시간 기록 | R7 | 수동 |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음. 저장 형식(트랙별 Top 3·점수)은 같다.

## 성능 영향 (예상)

창 수는 트랙 수의 약 4배다(2024-09-18: 120 → 469). 창당 0.6~0.8초(Dev 실측 중앙값 0.83초)로 6시간 방송 추천 시간은 약 1.4분 →
약 5~6분으로 예상한다. 창 하나의 제한 시간(`inference_timeout_seconds` 20초, `window_timeout_seconds` 30초)은 그대로다.
실제 값은 AC-11에서 MLflow로 확인한다.

## 로컬 재현 (2026-12-30, T6)

- `load_suggest_ranker`(로드 5.8초)로 `clews-129`(517곡, `verify_named_bundle` 통과)를 읽고, 129 코드의 `_select_windows`·`_merge`·`_top_songs`로
  2024-09-18 트랙 120개(끝 = 트랙 자체 끝)를 돌렸다.
- 결과: 1위 **19/21**(놓침 dryflower, 이젠 안녕), 0.75 기준 정답 **21 / 오답 0**, 0.70 기준 21 / 2. 13절 측정의 1위·0.75 값과 같다.
  0.70 기준 정답은 측정(23)보다 2개 적다. 측정은 트랙별로 잘라 둔 창 임베딩을, 재현은 방송 전체 wav에서 창을 잘라 써서 경계 점수가 조금 다르다.
- 창 469개, 320초(창당 0.68초, 이 PC CPU). 오디오 조각은 600초 조각 대신 방송 전체를 조각 하나로 넘겼다(조각 경계 근처 트랙의 창 수만 다를 수 있다).

## Dev 반영 기록 (2026-12-30, T7)

- 바뀐 2개 파일(`catalog.json` `29ab684a…`, `references.npz` `f4ef9d80…`)만 IAP `scp`로 VM 홈에 올리고, VM의 `clews-069` 6개 파일과 합쳐
  `install-recognition-bundle.sh <staging> clews-129`로 설치했다. 8개 SHA 모두 OK.
- 릴리스 `6c4d068`(아카이브는 LF로 만듦): 오버레이가 `clews-129`를 골랐다. 컨테이너 5개 healthy, `/api/health` 200.
- 백엔드 컨테이너 안에서 `verify_named_bundle` 통과, 517곡, catalog 해시 `29ab684a…`, `SUGGESTION_CONFIDENCE` 0.75, `WINDOW_OFFSETS` 6개.
- 릴리스 전 분석 대기·진행 작업 없음(done 2, failed 1). VM 홈에 올린 임시 파일은 지웠다.
- 남은 확인: 다음 분석 1건에서 런타임 `ready`, 추천 저장, MLflow `recognition.catalog_sha256 = 29ab684a…`, `window_seconds` 개수, 분석 시간.

## 범위 밖

- 셋리스트 해석기 수정·원래 방송 오디오 검증을 저장소 코드로(130).
- 로컬 실험의 자동 채움(020, `ingest/pipeline.py`의 20초 창)은 바꾸지 않는다.
- 상위 2개 창 평균 등 다른 점수 합치기, 리메이크 여러 판 넣기, 기존 408곡 한국어 이름 정리.
- 운영 적용(미리듣기 레퍼런스 사용권 재검토 전에는 하지 않는다).

## 미결 사항

없음.

## 검증 기록

spec-verify가 채운다.
