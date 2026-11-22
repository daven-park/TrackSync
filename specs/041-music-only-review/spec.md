---
id: "041"
title: YouTube Music 음원만 검수 검색
status: Done
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-10]
depends_on: ["040"]
---

# 041 YouTube Music 음원만 검수 검색

040은 일반YouTube 후보/공식채널클립도 허용했다. 사용자는 YouTube Music 음원만 요청했다.
실제Music 검색songs filter는 현재환경에서0건이며Music player metadata는 IU곡을ATV(오디오트랙)로 반환했다.
가져온후보를 Music의 등록유형으로 검증해 ATV만 반환·추가한다. 일반검색은 후보발견만 담당한다.

- R1(FR-16,NFR-10): Music player의 MUSIC_VIDEO_TYPE_ATV/공개·녹화 metadata만 음원으로 반환하며 OMV/UGC/라이브·private를 제외한다.
- R2(FR-16): 추가시에도Music검증을적용하며 기존일반영상ID재사용으로우회하지못한다. 오류와0건을구분한다.
- R3(FR-16,NFR-04): 제목/가수/길이·Music링크만보이고 metadata증거/SHA와pending·기존판정/400곡을보존한다. 음원취득/학습없음.

|AC|검증|R|티어|
|---|---|---|---|
|AC-1|Music ATV metadata만허용·ID/비공개/라이브/잘못된응답거절|R1|unit/합성HTTP|
|AC-2|검색결과Music음원만·일반영상직접추가/기존ID우회거절·장애502/0건구분|R1,R2|합성실행/실제조회|
|AC-3|Music전용문구/링크·교정/저장/재시작/MLflow·원본보존·375light/dark|R2,R3|HTTP/브라우저/보존검사|

범위: 실험검수도구. Music의라이브앨범도ATV면음원으로취급하며영상라이브클립은제외한다.
Music등록은곡일치/권리/서비스정확도의자동인증이아니다. Premium재생제한은metadata등록여부와구분한다.
미결 사항: 없음.

## 검증 기록
## 최종 검증 기록 (2026-11-22)

커밋 `769464217059905b1795d0aef1223b9f15c5ddde..3cbe5844ed36c48af09edc156483a3f0cb87abfc`. 고정7단계 ruff→format→mypy→unit→integration→coverage→e2e 통과.
All checks passed;303 files already formatted;Success: no issues found in61 source files.
앱frontend/DB/lock변경없음. 실험HTML은Node문법/Orca브라우저검증. e2e1skip은기본경로PANNs체크포인트미설치다.

```text
============== 536 passed, 175 deselected, 8 warnings in 13.92s ===============
============== 170 passed, 541 deselected, 2 warnings in 11.26s ===============
706 passed, 5 deselected, 8 warnings in 37.74s
========== 4 passed, 1 skipped, 706 deselected, 2 warnings in 10.85s ==========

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
src\setlister\pipeline\review_youtube.py                 92      0     12      0   100%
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
TOTAL                                                  2561      0    474      0   100%
```

|AC|실행 검증|결과|
|---|---|---|
|AC-1|test_music_audio / test_reject_non_music_audio / 합성MusicHTTP AT V·OMV·UGC·private/live·ID|통과|
|AC-2|041-check.py 일반영상/기존ID차단·장애비캐시 / 실제IstanU Music등록·라이브클립제외|통과|
|AC-3|041-browser.ps1 Music링크만·sameiframe·추가/교정/export/MLflow / light재캡처·dark375 /89SHA·prefix|통과|


|태스크|RED / GREEN|해시|
|---|---|---|
|T1|missing music_song RED /12passed GREEN|7d3088c|
|T2|RED N/A I/O / MusicATV·일반영상/기존ID차단·실제조회 GREEN|1e5017f|
|T3|RED N/A UI / 실제검색·저장·MLflow·Music링크·375 GREEN|8fb2910|
|T4|RED N/A docs /89SHA·actionprefix·F백업 GREEN|3cbe584|


계약과Music검증/오류/캐시/링크/기존ID정책일치. src Any/맨컬렉션/typeignore/도메인API의존/불필요추상화없음.
실제음원재생·청취곡명/경계·권리·전체Music카탈로그검색·서비스정확도·인덱스추가는확인하지않았다.
