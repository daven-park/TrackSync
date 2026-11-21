---
id: "040"
title: 검수 검색 국가 대체와 YouTube 음원 출처
status: Done
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-10]
depends_on: ["039"]
---

# 040 검수 검색 국가 대체와 YouTube 음원 출처

## 배경

039는 iTunes의 선택 country만 검색했다. 실제 로그의 관객이 될게/iu KR 응답은200 results0이며
같은 검색 US에는 IU I stan U/곡 목록이 있다. 검색 국가의0건을 곡 부재로 오해하게 했다.
사용자는 검색 방식 설명과 필요시 공식 YouTube/YouTube Music 음원 존재로 추가하도록 요청했다.
yt-dlp metadata 검색에서 IU의 _ZfT3M6ZKEM을 찾았고 Lookup의 track/artist/Provided to YouTube/Auto-generated를 확인했다.

## 요구사항

- R1(FR-16): iTunes 선택 국가가0건이고 US가 아니면 US도 검색하고 실제 응답 국가·시도 목록을 표시한다. 오류는0건으로 바꾸지 않는다.
- R2(FR-16): 같은 제목/가수로 YouTube metadata 검색을 명시적으로 실행하고 제목·채널·길이·출처 표기·원본/뮤직 링크를 보여준다.
- R3(FR-16,NFR-10): 선택 video ID를 서버에서 다시 조회한다. 유통 음원 표기 또는 인증채널+공식/VEVO 채널명의 후보만 등록하며
  인증 badge나 영상 제목 Official만으로 공식임을 확정하지 않는다. 실제 곡 일치는 사용자가 선택한다.
- R4(NFR-04,NFR-10): 새 metadata만 별도 내구성 저장·출처 SHA·조회 조건/오류·version을 export/MLflow에 연결하고 기존039 파일/action/400곡/83후보를 유지한다.
- R5(FR-16): 새 YouTube ID를 교정에 쓰고 재시작 후 재사용한다. 오류/없음/지연취소/부분실패/375px·영상 보존을 유지한다.

## 수용 기준

|AC|Given/When/Then|R|티어|
|---|---|---|---|
|AC-1|KR 검색0건이면 US 결과·실제US로 Lookup, provider오류는502|R1|합성HTTP/실제조회|
|AC-2|곡/가수 검색 시 YouTube 후보/출처/링크·없음/오류를 구분|R2|unit/HTTP/브라우저|
|AC-3|선택ID Lookup 후 음원 출처 기준·invalid/unverified/private/live 차단·중복 재사용|R3|unit/합성실행|
|AC-4|추가/판정/export/MLflow·재시작에 새ID/출처/version·pending을 유지하고 원본SHA가 같다|R4,R5|unit/합성HTTP/보존검사|
|AC-5|브라우저 실제 검색/추가·상태/오류/취소·같은iframe·라이트/다크375|R2,R5|브라우저|

## 범위와 미결 사항

로컬 검수 metadata 도구만 확장한다. 학습/레퍼런스 취득/인덱스 변경/020/021은 범위 밖이다.
미결 사항: 없음. 공식 후보는 자동 정답이 아니며 사용자 선택과 source evidence로 기록한다.

## 검증 기록

## 최종 검증 (2026-11-21)

커밋 범위 `70f3f2ac3ff8893f07e5fd9dacf61ba6742d195b..d8421bba64eeb499087ccd11b2878fb67163594a`. 고정7단계 ruff→format→mypy→unit→integration→coverage→e2e 통과.
All checks passed;298 files already formatted;Success: no issues found in61 source files.
앱 frontend/DB/lock 변경 없음. 실험 HTML은 Node syntax/Orca 실제브라우저로 검증했다.
e2e1skip은 기본경로의PANNs체크포인트미설치이며 신규추론/청취/서비스정확도로 표시하지 않는다.

```text
============== 524 passed, 175 deselected, 8 warnings in 11.20s ===============
=============== 170 passed, 529 deselected, 2 warnings in 7.80s ===============
694 passed, 5 deselected, 8 warnings in 25.57s
========== 4 passed, 1 skipped, 694 deselected, 2 warnings in 8.86s ===========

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
src\setlister\pipeline\review_youtube.py                 74      0     12      0   100%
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
TOTAL                                                  2543      0    474      0   100%
```

|AC|실행한 검증|결과|
|---|---|---|
|AC-1|040-store-check KR0→US/실제country·오류 / 실제관객이될게검색/저장|통과|
|AC-2|test_youtube_source_evidence·invalid_metadata / HTTP search / 실제8개+링크+empty/error UI|통과|
|AC-3|unit 입력/출처/private/live / store ID불일치·출처부족·동시중복 / HTTP400·403·502|통과|
|AC-4|test_youtube_catalog_versions·rejects_foreign_base / correct·export·MLflowCODE·재시작 /89SHA·prefix|통과|
|AC-5|040-browser-check/finish/add-completed/restart: KR→US·YouTube선택/신규추가·stale/partialretry·sameiframe·375light/dark|통과|


|태스크|RED / GREEN|커밋|
|---|---|---|
|T1|ModuleNotFoundError RED /31passed GREEN|b3c0269|
|T2|2failed missingfunction RED /33passed GREEN|cee897e|
|T3|RED N/A I/O / synthetic store+real KR/YouTube GREEN|39afc67|
|T4|RED N/A I/O / HTTP+metadata-only MLflow+CODE GREEN|6d9318c|
|T5|RED N/A UI / real search/add+negative+restart+375 GREEN|50c0c06|
|T6|RED N/A docs /89SHA+prefix+F backup GREEN|d8421bb|


계약 대조: fallback response국가/입력·오류·YouTubesource400/502·metadata40/version·action37·고정400곡 유지 일치.
새 src Any/맨컬렉션/typeignore·도메인API의존·구현하나뿐인추상화 없음. src100%와 scripts수동실행 커버리지는 구분한다.
실제 곡일치/전체가창 경계·YouTube 공식권리의 자동인증·독립정답·인덱스추가는 확인하지 않았다.
