---
id: "035"
title: MLflow Dataset·Trace·코드 평가 연결
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-04, NFR-10]
depends_on: ["033", "034"]
---

# 035 MLflow Dataset·Trace·코드 평가 연결

## 배경

034는 과거033의 지표와 입력 artifact를 보존했다. MLflow3.18.0의 GenAI 메뉴는 보이지만
native evaluation Dataset·실행 Trace·assessment가 없어 Dataset/Traces/Dashboard에서 활용할 기록이 없다.
사용자는 미리 연결하면 좋은 기능을 실제로 연결하도록 요청했다.

## 요구사항

- R1. 033 개발셋의 SONG46/NONE6을 native Dataset으로 등록한다. SKIP은 제외하고 기대값·영상·row·라벨 hash를 보존한다.
  새 공개영상3개62챕터는 별도 draft Dataset에 expectations 없이 등록하며 test로 평가하지 않는다. (FR-15, NFR-10)
- R2. 오늘 실제로 수행하는 캐시 벡터 로드·곡별 cosine max 검색·임계값 판정만 Trace에 기록한다.
  입력은 row 식별자이며 정답·챕터 제목은 검색에 전달하지 않는다. 모델 추론/음원 디코딩/SEG는 실행하지 않았다고 표시한다. (FR-15, NFR-04, NFR-10)
- R3. 정답이 없는 상태와 명시적 NONE을 구별한다. 정답 없이 평가하면 오류다. SONG top1/top5,
  정답 수락·오답 수락·NONE 거절·전체 판정 정확도를 코드 기반 scorer로 남긴다. 빈 분모는 적용 제외다. (FR-15, NFR-10)
- R4. 4모델 각각52개 재검색을 offline GenAI evaluation run으로 기록하고 Dataset·Trace·assessment와 연결한다.
  034의 service_metrics와 대조하고 당시 top1/top5와 불일치하면 실패한다. threshold는 기존값으로 고정하며 최적화하지 않는다.
  같은 코드 평가 규칙을 Judges registry에 수동 실행용으로 등록한다. 외부 LLM과 자동 monitor는 사용하지 않는다. (FR-15, NFR-10)
- R5. run에 Git revision/dirty·코드/입력/벡터 SHA·환경·실행모드·제한을 보존하고 UI의 Dataset/Traces/Evaluation runs/Dashboard를 실제 확인한다.
  E:의 DB/artifact를 유지하고 F:에 일관된 SQLite backup과 artifact를 복사한다. (FR-15, NFR-04)
- R6. 검증된 CLEWS 오답 수락 Trace가 있으면 코드로 관측한 개발셋 오류라는 근거와 함께 수동 Issue로 연결한다.
  원인을 확정하거나 독립 서비스 오류율로 일반화하지 않는다. 자동 AI issue detection은 사용하지 않는다. (FR-15, NFR-10)

## 수용 기준

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 정답 필드 누락 또는 빈 song ID, When 평가 DTO 생성, Then 거절하며 명시적 null은 NONE으로 유지한다 | R3 | unit |
| AC-2 | Given SONG 정답/오답/거절 및 NONE 수락/거절, When 평가, Then top1/top5와 수락·판정 결과가 분모에 맞고 NONE의 SONG 지표는 null이다 | R3 | unit |
| AC-3 | Given 기존 입력과 미검수 후보, When 등록, Then 개발 Dataset52개와 draft62개가 조회되며 draft에는 기대값/출력이 없고 unreviewed다 | R1 | 실행 확인 |
| AC-4 | Given 대표 쿼리, When 실제 캐시 검색, Then trace ID를 즉시 저장하고 60초 이내 persisted readback으로 실제 검색 span·시각·실험을 확인한다 | R2 | 실행 확인 |
| AC-5 | Given 고정 캐시4개, When 코드 기반 평가, Then 모델별52개 Trace·assessment·연결 run이 남고 기존 순위·service_metrics와 일치하며 코드 규칙이 수동용 Judge로 조회된다 | R2, R3, R4 | 실행 확인 |
| AC-6 | Given 저장된 실행, When UI 조회·복구자료 확인, Then Dataset/Traces/Evaluation runs/Dashboard의 실제 기록과 입력 hash·backup 무결성이 확인된다 | R5 | 실행/문서 확인 |
| AC-7 | Given 검증된 오답 수락 결과, When 수동 Issue 생성, Then 해당 run/Trace의 실제 예측·정답·고정threshold 근거가 연결되고 독립 검수 전 pending이다 | R6 | 실행 확인 |

## 범위·결정

MLflow는 실험 GPU 환경·scripts에만 사용한다. 앱 API/DB/프론트/pyproject/uv.lock은 변경하지 않는다.
추가 학습·새 음원 다운로드·미검수 후보 점수 조회·020/021 구현·외부 LLM 호출은 범위 밖이다.
LLM Judges·자동 Issues 작업은 실제 정답 검수와 독립 평가 뒤 별도로 결정한다. 없는 기록을 채우지 않는다.
OSS Dataset은 새 digest 이름으로 만들고 JSON 사본을 artifact에 저장한다. 과거 run을 소급해 실행 Trace로 만들지 않는다.
캐시 재실행은 독립 서비스 정확도 검증이 아니며 기존 개발셋 편향과 긴 챕터 max검색 한계가 유지된다.

## 계약

[contract.md](contract.md). 앱 도메인·ERD 변경 없음. 034의 실험 계약에 대한 별도 관측 도구다.

## 미결 사항

없음.

## 검증 기록

2026-11-18, 구현 범위 `336cc2b..b083338`. 모든 태스크 완료·커밋 후 깨끗한 작업 트리에서 고정7단계를 실행했다.
ruff check → format(265 files) → mypy(57 source files) → unit → integration → coverage → e2e 모두 exit0.
E2E 전8000/3000/8099 포트 비점유·실제 data DB sources=[]를 read-only로 확인했다.
E2E skip1은 기존 PANNs checkpoint 부재다. 프론트 변경이 없어 이번에는 프론트 파이프라인을 실행하지 않았다.

```text
============== 388 passed, 175 deselected, 8 warnings in 11.60s ===============
=============== 170 passed, 393 deselected, 2 warnings in 8.32s ===============
558 passed, 5 deselected, 8 warnings in 26.88s
========== 4 passed, 1 skipped, 558 deselected, 2 warnings in 10.00s ==========
```

파일별 커버리지 원문:

```text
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
src\setlister\catalog\itunes.py                          96      0     12      0   100%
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
src\setlister\pipeline\build_catalog_index.py            83      0     16      0   100%
src\setlister\pipeline\build_reference_db.py             28      0      2      0   100%
src\setlister\pipeline\compare_audio.py                  18      0      0      0   100%
src\setlister\pipeline\evaluate.py                       42      0     12      0   100%
src\setlister\pipeline\experiment_tracking.py           102      0     20      0   100%
src\setlister\pipeline\recognition_eval.py               87      0     20      0   100%
src\setlister\pipeline\recognition_observability.py      28      0      0      0   100%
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
TOTAL                                                  2209      0    368      0   100%
```

| AC | 검증 | 결과 |
|---|---|---|
| AC-1 | test_expected_query_requires_explicit_label | 통과 |
| AC-2 | test_assess_retrieval_distinguishes_rank_and_acceptance (6 cases) | 통과 |
| AC-3 | datasets stage+native get_dataset/to_df |52/62·draft 기대값 없음|
| AC-4 | smoke→timeout60 verify-smoke |4span·ID·시각·실험·입출력 일치|
| AC-5 | evaluate4개→verify→judge |208trace·1,016feedback·48artifact·과거 지표 일치·registry v1|
| AC-6 | Orca UI+SQLite backup+SHA |표시 확인·10run·240파일|
| AC-7 | issues stage+IssueReference+Orca evidence |pending1건·실제2span 연결|

| 태스크 | RED / GREEN | 커밋 |
|---|---|---|
| T1 | import 실패 RED / 7 passed GREEN | fa17571 |
| T2 | N/A 실행 / native Dataset readback | f0bd95b |
| T3 | N/A 실행 / 4span·timeout60 readback | dba33ba |
| T4 | N/A 실행 / 208trace·1,016feedback·48artifact·과거 지표 일치 | 3a73a9b |
| T5 | N/A 실행 / registry v1·재구성 실행·UI OFF | 9fc91fc |
| T6 | N/A 실행 / pending Issue1·Trace/span 근거 | 61685d8 |
| T7 | N/A 문서/실행 / UI·backup240파일 | b083338 |

계약/코드 대조: src에 MLflow/API 의존 없음. Any·맨 컬렉션·type ignore·단일구현 추상화 없음.
앱 ERD/API/프론트/pyproject/uv.lock 변경 없음. 기존 catalog/answers/results/cache 불변.
실행 확인 원문은 `.agent-reports/035-*.log`, 영수증은 E: observability-035에 보존했다.
UI Dataset62/개발52·평가4run·Traces·Dashboard·Judge Version1/OFF·Issue1건/span evidence 확인.
스크린샷은 `.agent-reports/035/`. 외부 MLflow UI를 사용했고 TrackSync 화면 자체는 변경하지 않았다.
backup `F:/TrackSync/experiment-backups/20261118-001018`: DB integrity ok·10run·240파일 SHA 일치.
다음 차례는 독립 라벨 검수→서비스 평가 스펙→020 연결 결정이며 자동으로020/021을 시작하지 않는다.


