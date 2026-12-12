---
id: "043"
title: 창별 수락과 연속 지지 구간 개발 검증
status: Done
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-10]
depends_on: ["042"]
---

# 043 창별 수락과 연속 지지 구간 개발 검증

042의 CLEWS 확장 인덱스는 전체 후보 max 6/6, 실제 검수창 4/6이다.
긴 후보의 일부에서 높은 점수가 나왔다는 이유로 전체에 곡명을 붙일 수 없다.
사용자는 후속 단계를 자율 진행하고 실제 사람의 도움이 필요할 때만 요청하도록 지시했다.

- R1(FR-16,NFR-10): 점수·동일 창의 곡별 margin·동일 창의 CQTNet 합의로 창별 보류 이유를 반환한다. 정답은 입력받지 않는다.
- R2(NFR-10): 같은 곡의 연속 수락 창 2개 이상만 지지 구간으로 반환하며 보류 창·곡 변경·누락 간격을 넘지 않는다.
  이 범위는 가창 경계나 전체 후보의 정답으로 표시하지 않는다.
- R3(NFR-04,NFR-10): 042 동결 입력/400·405곡/두 모델의 모든 창을 재검색하고 검수창 주지표와 전체 구간을 분리한다.
  6개 곡의 정답 reference를 통째로 제외한 반사실을 proxy unknown으로 기록하며 실제 미지곡 성능으로 주장하지 않는다.
- R4(NFR-10): 코드·사전 고정 규칙·입력 SHA·전체 실패/보류·MLflow 계보·해석 한계를 보존한다.
  정규화 캐시에서 공식 raw 거리를 복원하지 않으며 다음 독립 수집에서 raw 보존이 필요함을 명시한다.

|AC|Given/When/Then|R|티어|
|---|---|---|---|
|AC-1|경계 점수·margin·모델 합의/불일치·결측/비유한 입력에서 창별 수락과 이유가 일관된다|R1|unit|
|AC-2|연속/단일/중간 보류/곡 변경/간격/빈 입력/역순에서 지지 구간을 정확히 반환하거나 잘못된 입력을 거절한다|R2|unit|
|AC-3|동결 입력을 검증하고 83개×두 인덱스의 모든 창·검수창·unknown proxy를 누락 없이 저장하며 재실행 동일 결과다|R3|실자료 실행|
|AC-4|MLflow 신규 개발 run·내용 hash·전체 결과·정답 제외 분모·한계/다음 단계가 기록되고 원본이 유지된다|R4|실자료/문서|

미결 사항: 없음.
모델/threshold 튜닝·새 모델 학습·실서비스/037 검수화면 변경·실제 가창 경계 확정·020/021은 범위 밖이다.
threshold 0.6362808346748352 / margin 0.05 / 20초 창·10초 hop / 연속 최소 2개를 비교 전에 고정한다.
이는 보수적인 개발 가설이며 신규 데이터에서 효능을 검증하기 전까지 승격하지 않는다.

## 검증 기록
## 최종 검증 (2026-11-23)

범위 `350cd48bc1eff823e11cecb4c26baa0ab0ee7b88..53a5b84706f8c795ba66067fd64a1a1a2e516222`. ruff→format→mypy→unit→integration→coverage→e2e 고정 순서 통과.
All checks passed;321 files already formatted;Success: no issues found in63 source files.
e2e 전 8000/3000/8099 비어 있음, 실제 DB sources=[] 확인. e2e 프로세스는 테스트가 종료했다.
기본 CPU 테스트 경로 PANNs checkpoint 미설치로 1skip이며 이 실험은 PANNs 재추론이 아니다.

```text
============== 566 passed, 175 deselected, 8 warnings in 20.03s ===============
============== 170 passed, 571 deselected, 2 warnings in 16.00s ===============
736 passed, 5 deselected, 8 warnings in 53.98s
========== 4 passed, 1 skipped, 736 deselected, 2 warnings in 23.00s ==========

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
src\setlister\pipeline\review_diagnostics.py             79      0     20      0   100%
src\setlister\pipeline\review_youtube.py                 92      0     12      0   100%
src\setlister\pipeline\segment_eval.py                  127      0     20      0   100%
src\setlister\pipeline\window_acceptance.py              61      0     20      0   100%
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
TOTAL                                                  2701      0    514      0   100%
```

|AC|실행한 테스트/검증|결과|
|---|---|---|
|AC-1|test_local_acceptance / test_invalid_vote_or_policy 11 cases|통과|
|AC-2|test_supported_spans / test_unsorted_windows_are_rejected 10 cases|통과|
|AC-3|83×2 / 663창×2 / 6 proxy / 반복 bytes SHA / protocol 변조 거절|통과|
|AC-4|FINISHED 신규 run / 83 실제 저장 trace / 동일 재게시 / 042 원본 보존|통과|

|태스크|RED / GREEN|해시|
|---|---|---|
|T1|ModuleNotFoundError / 11 passed|1590014|
|T2|missing supported_spans / 21 passed|5961969|
|T3|N/A I/O / 전체 재검색·동일성·변조 거절|114b34f|
|T4|N/A I/O / MLflow·재게시·원본·보고|53a5b84|


계약 대조: 순수 DTO·시간순/연속 가드·같은창 합의·preview label 범위·proxy 조건·고정 threshold 일치.
Any/맨컬렉션/typeignore/API 의존/불필요한 추상화 없음. 앱 API/DB/frontend/UI 변경 없음.
전체 후보/가창 경계/실제 unknown·BGM/talk의 정답은 확인하지 못했으며 새 독립 청취가 필요하다.



