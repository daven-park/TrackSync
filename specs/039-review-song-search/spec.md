---
id: "039"
title: 검수 중 온라인 곡 검색과 추가
status: Done
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-08, NFR-10]
depends_on: ["037", "038"]
---

# 039 검수 중 온라인 곡 검색과 추가

## 배경

사용자는 들린 곡이 기존 목록에 없을 때 검색해서 추가하도록 요청했다.
현재 chooser는 config.catalog400개만 검색하며 ReviewStore.save도 그 ID만 허용한다.
기존 ItunesClient/공개 Search·Lookup API를 활용해 사용자가 고른 곡을 별도 추가 목록에 보존한다.

## 요구사항

- R1. 곡명·가수 자유 검색과 US/KR/JP store 선택을 제공한다. 명시적 검색 버튼으로 최대20곡의
  제목·가수·앨범·길이·프리뷰 유무를 보여주며 검색중/없음/실패를 구분한다. (FR-16,NFR-08)
- R2. 선택한 provider ID를 서버에서 Lookup으로 다시 확인한 뒤 metadata를 추가한다.
  같은 track ID가 기존 seed 별칭 ID 또는 추가 목록에 있으면 그 ID를 재사용한다. 브라우저의 임의 제목은 신뢰하지 않는다. (FR-16,NFR-10)
- R3. 새 곡은 현재 항목 교정과 이후 지역 목록 검색에 즉시 사용한다. 추가와 판정 저장은 각각 내구성 있게 기록하고
  추가 성공/판정 실패도 구분한다. 현재 영상 재생/검수 기록/legacy는 보존한다. (FR-16,NFR-08)
- R4. 추가 metadata는 등록 대기 상태로 저장하며 자동 인식에 이미 반영된 것처럼 표시하지 않는다.
  고정400곡 catalog/config/reference/query/기존 scores를 변경하지 않고 학습/재임베딩은 하지 않는다. (NFR-04,NFR-10)
- R5. provider 응답 bytes/hash/URL/시각과 선택 metadata·추가 시각·base SHA·파생 catalog version을 보존한다.
  export/MLflow action artifact에 새 곡 metadata와 원래400곡 포함 여부를 연결한다. (FR-16,NFR-10)
- R6. malformed/위조 입력·외부 Origin·provider 장애를 처리하고, 오류를 검색 결과0개/정답으로 기록하지 않는다.
  원본 음원은 다운로드하지 않는다. (NFR-04,NFR-10)

## 수용 기준

|ID|Given / When / Then|R|티어|
|---|---|---|---|
|AC-1|유효/빈/잘못된 검색 입력에서 검증하고 명시적 iTunes song 검색 결과와 오류/없음을 구분한다|R1,R6|unit/합성HTTP/실제조회|
|AC-2|선택 ID lookup 후 새 곡을 보존하고 기존 seed/추가 track ID는 중복 없이 재사용한다|R2|unit/합성HTTP|
|AC-3|새 곡 추가 후 교정/재시작/기록 수정·검색이 동작하고 부분 실패/이전 영상 상태를 보존한다|R3|브라우저/HTTP|
|AC-4|추가 곡은 registration_pending이며 고정400곡/83후보/기존 입력은 그대로이고 자동 정확도/학습을 주장하지 않는다|R4|unit/hash대조/UI|
|AC-5|provider response와 추가 목록·version·action metadata가 export/MLflow에 연결되어 새 target을 해석할 수 있다|R5|합성실행/원본대조|
|AC-6|위조 body/미지원국가/unknown ID/외부Origin/provider 오류를 거절하고 실패를 보존한다|R6|unit/합성HTTP|

## 범위

실험용039 metadata 추가/검색과 기존037/038 검수 도구 연결이다. 앱 DB/API/프론트·020/021·모델/인덱스 재빌드는 범위 밖이다.
자동 인식에 반영하려면 별도 레퍼런스 취득/임베딩/인덱스 버전 검증이 필요하다. 새 metadata는 assisted_review다.

## 미결 사항

없음. 기존 provider iTunes, 기본 US·선택 KR/JP, 제목/가수/앨범을 사용자가 보고 선택한다.

## 검증 기록

## 최종 검증 기록 (2026-11-21)

커밋 범위 `4af30b3f64708eb67e705261e92bc1f14025310f..f33eaf9ec1436f97c50f4597ab438e4e64269615`. 고정7단계 ruff→format→mypy→unit→integration→coverage→e2e 통과.
ruff All checks passed;291 files already formatted;Success: no issues found in60 source files.
앱 frontend/lock/DB는 변경하지 않았으므로 프론트 파이프라인은 실행하지 않았다. 실험 HTML은 Node syntax와 Orca 브라우저로 검증했다.
e2e의1skip은 기본 경로의 PANNs 체크포인트 미설치다. 모델 검증/추론을 새로 한 것으로 표시하지 않는다.

```text
============== 491 passed, 175 deselected, 8 warnings in 12.16s ===============
=============== 170 passed, 496 deselected, 2 warnings in 8.72s ===============
661 passed, 5 deselected, 8 warnings in 26.57s
========== 4 passed, 1 skipped, 661 deselected, 2 warnings in 9.76s ===========

Name                                                  Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------------------------
src\setlister\__init__.py                                 0      0      0      0   100%
src\setlister\api\__init__.py                             0      0      0      0   100%
src\setlister\api\auth.py                                52      0      8      0   100%
src\setlister\api\e2e_session.py                         32      0      6      0   100%
src\setlister\api\main.py                                29      0      0      0   100%
src\setlister\api\ownership.py                           16      0      2      0   100%
src\setlister\api\routers\__init__.py                     0      0      0      0   100%
src\setlister\api\routers\auth.py                        55      0      4      0   100%
src\setlister\api\routers\jobs.py                        95      0     16      0   100%
src\setlister\api\routers\songs.py                       17      0      2      0   100%
src\setlister\api\routers\timeline.py                    13      0      0      0   100%
src\setlister\api\routers\tracks.py                      34      0      2      0   100%
src\setlister\api\schemas.py                             80      0      0      0   100%
src\setlister\api\seed.py                                17      0      2      0   100%
src\setlister\catalog\__init__.py                         0      0      0      0   100%
src\setlister\catalog\answers.py                         75      0     14      0   100%
src\setlister\catalog\build.py                          170      0     56      0   100%
src\setlister\catalog\itunes.py                          98      0     12      0   100%
src\setlister\catalog\models.py                          36      0      0      0   100%
src\setlister\catalog\seed_catalog.py                    25      0      6      0   100%
src\setlister\db\__init__.py                              0      0      0      0   100%
src\setlister\db\database.py                             22      0      4      0   100%
src\setlister\db\models.py                              109      0      0      0   100%
src\setlister\features\__init__.py                        0      0      0      0   100%
src\setlister\features\base.py                            8      0      0      0   100%
src\setlister\features\chroma.py                         18      0      2      0   100%
src\setlister\features\datacos_loader.py                 17      0      6      0   100%
src\setlister\features\synthetic.py                      26      0      2      0   100%
src\setlister\index\__init__.py                           0      0      0      0   100%
src\setlister\index\vector_store.py                      59      0     18      0   100%
src\setlister\ingest\__init__.py                          0      0      0      0   100%
src\setlister\ingest\ffmpeg.py                           31      0      6      0   100%
src\setlister\ingest\orchestrator.py                     33      0      6      0   100%
src\setlister\ingest\pipeline.py                         84      0      8      0   100%
src\setlister\ingest\resume.py                           40      0     10      0   100%
src\setlister\ingest\retry.py                            13      0      4      0   100%
src\setlister\ingest\size_check.py                       31      0      8      0   100%
src\setlister\ingest\youtube.py                          19      0      6      0   100%
src\setlister\pipeline\__init__.py                        0      0      0      0   100%
src\setlister\pipeline\assisted_review.py               101      0     42      0   100%
src\setlister\pipeline\build_catalog_index.py            83      0     16      0   100%
src\setlister\pipeline\build_reference_db.py             28      0      2      0   100%
src\setlister\pipeline\compare_audio.py                  18      0      0      0   100%
src\setlister\pipeline\evaluate.py                       42      0     12      0   100%
src\setlister\pipeline\experiment_tracking.py           102      0     20      0   100%
src\setlister\pipeline\label_review.py                   90      0     38      0   100%
src\setlister\pipeline\recognition_eval.py               87      0     20      0   100%
src\setlister\pipeline\recognition_observability.py      28      0      0      0   100%
src\setlister\pipeline\review_catalog.py                 67      0     14      0   100%
src\setlister\pipeline\segment_eval.py                  127      0     20      0   100%
src\setlister\segmentation\__init__.py                    0      0      0      0   100%
src\setlister\segmentation\audioset.py                   50      0     14      0   100%
src\setlister\segmentation\frames.py                     17      0      6      0   100%
src\setlister\segmentation\heuristic.py                  34      0      2      0   100%
src\setlister\segmentation\panns.py                      60      0      8      0   100%
src\setlister\segmentation\spans.py                      40      0      8      0   100%
src\setlister\segmentation\store.py                      21      0      0      0   100%
src\setlister\tracklist\__init__.py                       0      0      0      0   100%
src\setlister\tracklist\schemas.py                       50      0      4      0   100%
src\setlister\tracklist\service.py                       70      0     26      0   100%
-------------------------------------------------------------------------------------------------
TOTAL                                                  2469      0    462      0   100%
```

| AC | 실행한 검증 | 결과 |
|---|---|---|
|AC-1|test_review_catalog_metadata*·test_search_tracks* / store·HTTP·실제검색·브라우저empty/error|통과|
|AC-2|test_review_catalog_deduplicates_and_versions·versions_are_stable_and_bound_to_inputs / HTTP Lookup·위조/중복·동시추가|통과|
|AC-3|브라우저 혜성 추가/교정/기록→서버 재시작→다른 표본에 추가곡 저장 / partial failure / same iframe|통과|
|AC-4|89입력 SHA 동일·기존action prefix·pending badge / inference catalog400 / 원래83후보 유지|통과|
|AC-5|raw response SHA/receipt·export metadata/version·metadata-only MLflow·CODE nativefeedback·F backup|통과|
|AC-6|unit 입력/오류 / HTTP400·403·404·502 / UI 오류·stale·취소·프리뷰없음|통과|


|태스크|RED / GREEN|커밋|
|---|---|---|
|T1|20invalid/preview metadata RED→GREEN|0a4158e|
|T2|missing functions RED→GREEN|c74248b|
|T3|confirmed3failed AttributeError→53passed|33055ca|
|T4|RED N/A I/O / provider·dedup·cache·receipt GREEN|f9d4943|
|T5|RED N/A I/O / HTTP·metadata-only MLflow·CODE feedback GREEN|9a331b3|
|T6|RED N/A UI / real search·negative injection·restart·375 GREEN|780997d|
|T7|RED N/A docs / 89SHA·prefix·F backup GREEN|f33eaf9|


계약 검토: GET/POST 입력·상태·화면 상태·metadata/version·action37·원래400곡 경계가 계약과 일치한다.
새 src에 Any/맨 컬렉션/type ignore·도메인→API 의존·구현 하나뿐인 추상화 없음.
375px 라이트/다크 스크린샷을 직접 열어 확인했다. 브라우저 console errors0이며 외부 장애/부분실패는 합성 주입과 구분했다.
실제곡/전체 가창 경계 청취 검증·자동 인식 추가 반영·서로 다른 호스트 복구는 확인하지 않았다.
