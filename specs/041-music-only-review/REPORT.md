# 041 YouTube Music 음원만 검수 검색

2026-11-22. 사용자요청에따라일반YouTube영상허용을Music등록오디오로좁혔다.

일반검색은8개후보ID발견만담당한다. Music WEB_REMIX player metadata를Music도메인에직접조회해
MUSIC_VIDEO_TYPE_ATV와동일ID/nonprivate/nonlive인항목만반환한다. Music이음원전체를반환했다고주장하지않는다.
실제Music songs검색은현재환경에서0건이었고일부Music음원재생은Premium제한이지만metadata등록은확인가능했다.
OMV/UGC/podcast·일반영상의Music유형누락은제외하고ID/응답구조이상·장애는502로구분한다.
일반팬영상에도Music premium안내가붙어재생상태만으로오디오를인증하지않는다.

실제IU검색에서I stan U오디오가남고공식라이브클립 O-1FpjPP6_c는제외됐다. 결과수/순위는후보검색시각에따라변하며정답이아니다.
합성provider에서ATV만허용·OMV/UGC/유형없음거절·기존일반영상ID우회차단·오류비캐시·기존record prefix보존을확인했다.
원래유형누락을모두502로처리하자실제일반팬영상이전체검색을막았다. 실제응답을기록하고계약을먼저수정해
동일ID의유효metadata에Music유형이없는경우를정상제외로처리했다. ID/구조/네트워크장애는숨기지않는다.

순수unit12개로ATV/ID/길이/비공개/라이브/비ATV를검증했다. 기존schema40/ID/oldmodeldump를변경하지않고
source_evidence youtube_music_audio와Music응답SHA를추가음원에사용했다.
별도synthetic UI에서실제검색→Music링크만확인→추가/교정/export→MLflowaction동기화를확인했다.
375light/dark 가로overflow0,같은방송iframe,console errors0. 실제자료에는검색만실행하고시험판정은쓰지않았다.
초기light전체스크린샷의stitched캡처가깨져고정viewport증거를다시남긴다. dark화면은직접열어확인했다.

음원등록과곡일치/권리/독립정답/자동인식정확도는구분한다. Music내라이브앨범오디오는ATV면허용한다.
오디오취득·학습·index변경·020/021은하지않았다. 기본iTunes검색은유지한다.
최종검증/원본대조/백업/태스크해시는아래기록한다.

보존/백업: {"checked_at": "2026-11-22T06:33:25.061810+00:00", "immutable_files": 89, "all_sha_equal": true, "action_prefix_preserved": true, "real_actions_at_check": 1, "real_catalog_size": 401, "inference_catalog_size": 400, "candidates": 83, "synthetic_mlflow_run": "9a275fe2777640e0a44db0e260f611a9", "synthetic_trace_ids": ["tr-7a78dbc9f9348f4788103ea26d0efdac"], "yt_dlp_version": "2026.08.19", "code_head": "8fb2910ca60100942f620a65bb1218faaacdde56"}
{"backup": "F:\\TrackSync\\experiment-backups\\20261122-153326-041", "sqliteIntegrity": "ok", "runCount": 16, "verifiedFiles": 1475, "rawAudioCopied": false, "browserDraftsCopied": false, "physicalDiskIndependence": "not independently confirmed"}
사용자가직접저장한실제action/추가곡은유지했다. E/F물리적독립·다른호스트복구·브라우저저장은확인하지않았다.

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
