---
id: "037"
title: 자동 초안과 예외 중심 간편 검수
status: Done
milestone: M4
domains: [REC, SEG]
prd: [FR-14, FR-15, FR-16, NFR-04, NFR-10]
depends_on: ["033", "035", "036"]
---

# 037 자동 초안과 예외 중심 간편 검수

## 배경과 요청 변경

사용자는 036의62챕터 전수 청취·구간/곡/근거 입력이 복잡하다며 가능한 항목을 자동 처리하고 문제가 의심되는
결과만 사람이 확인하도록 요청했다. 이번 명시적 요청은 기존 ‘새 영상 점수 조회 전 전체 독립 검수’ 순서를
assisted review에서 변경한다. 036의 원본 packet·검수 초안·검증 로직은 보존한다.
예측을 보여준 자료는 assisted_review로 기록하며 독립 test 정답으로 승격하지 않는다.

## 요구사항

- R1. 3개 영상의 실제 오디오를 PANNs 운영 매핑/병합 규칙으로 분석하고 실제 가창 후보에 CLEWS·CQTNet 검색을 수행해
  자동 초안을 만든다. 기존033 normalized cosine 인덱스/threshold는 초안용이다. 모델·hash·설정·장치·실패·진행률을 남긴다.
  단계/청크별 재개가 가능하고 처리가 끝난 원본/임시 오디오는 삭제한다. (FR-14,FR-15,NFR-04)
- R2. score가 기존 threshold 미만이면 곡명을 자동 보류한다. 수락 후보에서 작은 top1/top2 margin·모델 불일치·
  청크별 곡 충돌 등을 위험 사유로 표시한다. 분석 실패/미실행을 노래 없음으로 표시하지 않는다.
  규칙의 점수는 확률/검증된 정확도가 아니다. (FR-15,NFR-10)
- R3. 첫 화면에는 확인 필요 항목을 한 개씩 보여주고 원본 해당 시각 재생·맞아요/다른 곡/노래 아님/모르겠어요를 제공한다.
  시간·구간·근거·검수자 등 고급 항목은 기본 화면에서 숨긴다. 원클릭 판정은 자동 저장하며 JSON 수동 저장도 제공한다.
  자동 정리/보류는 접어두고 전체62챕터 검수를 요구하지 않는다. (FR-15,FR-16)
- R4. 자동 판정·사람 확인·미확정/보류·오류를 구별해 보존한다. 자동값을 human reviewed로 채우지 않는다.
  기존036 브라우저 draft를 덮어쓰지 않고 이전 화면/파일로 접근 가능하게 한다. (FR-16,NFR-10)
- R5. 예외 밖의 오류/미검출 확인을 위한 고정seed 무작위30초 표본을 영상별3개 사전 선택해 선택형 별도 목록으로 제공한다.
  표본 화면에는 모델 제안을 숨긴다. 예외만 검수한 비율을 전체 정확도로 발표하지 않고 표본 규모·검수 방식·제외량을 보존한다. (FR-14,NFR-10)
- R6. 실제 분석/검수 action을 E:에 보존하고 MLflow에 assisted_review·machine_suggested/human_confirmed 계보로 구분한다.
  원본 catalog/labels/results는 유지하며 새 자료가 독립 test로 재사용되지 않도록 계약/문서를 갱신한다. (FR-15,FR-16,NFR-10)

## 수용 기준

| ID | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | Given low score·margin 경계·모델/청크 불일치·정상 후보, When triage, Then 자동 보류/확인 필요/자동 초안과 이유가 결정적이며 None/error를 정답으로 만들지 않는다 | R2 | unit |
| AC-2 | Given 영상 길이·고정seed, When 표본 선택, Then 영상별3개의 유효30초 구간이 모델 점수와 무관하게 재현된다 | R5 | unit |
| AC-3 | Given 올바른/잘못된 검수action, When 저장, Then 유효action만 append되고 unknown item·잘못된 song ID/동작은 거절된다 | R3,R4 | unit/integration |
| AC-4 | Given 기존 후보 metadata와 실제 audio, When resume runner, Then 진행/실패/후보/두 모델 실제 결과·hash를 보존하고 처리 후 audio 삭제, 오류는 별도로 남긴다 | R1,R6 | 실제 실행 확인 |
| AC-5 | Given 간편 화면, When 제안 확인/곡 교정/비가창/미확정 판정, Then 원클릭 저장·복원되고 자동값/human 구분과 예외 기본목록·재생 링크가 보인다 | R3,R4 | 합성 브라우저/실제 UI 확인 |
| AC-6 | Given snapshot/MLflow/기존036 자료, Then 원본 보존·assisted role·사람/자동 계보·표본 및 선택편향 한계가 표시된다 | R4,R5,R6 | 실행/문서 확인 |

## 범위

실험용 scripts/로컬 검수 도구다. 020 운영 Recognizer/앱 API/DB/프론트/lock·추가학습·외부 LLM 호출은 변경하지 않는다.
자동 초안은 독립 정답이 아니다. 036의 전수 검수 게이트는 독립 청취 모드에 남고037 간편 검수에는 적용하지 않는다.
처음부터 전수 검수나 서비스 정확도 보장을 요구하지 않는다. 실제 결과 수량은 실행 후에만 표시한다.

## 미결 사항

없음. 사용자 최신 요청으로 자동 분석과 예측 노출을 허용했다. 점수/모델 선택은 초안용 기존 조건으로 고정한다.

## 계약

[contract.md](contract.md). 앱 ERD/서비스 포트 변경 없음.

## 검증 기록

2026-11-21. 정의 Ready·태스크 Planned·T1–T8 구현 완료 후 깨끗한 작업 트리 b90ea21에서
고정7단계 ruff→format→mypy→unit→integration→coverage→e2e를 순서대로 실행했다.
ruff 통과, format280파일, mypy59 source files. E2E 전8000/3000/8099 비점유·실제 DB sources=[]를 read-only로 확인했다.
PANNs e2e1개는 기본 경로 checkpoint 부재로 skip이다. 별도 GPU 실제 추론86청크/83후보를 이 skip과 구분한다.

```text
============== 466 passed, 175 deselected, 8 warnings in 31.70s ===============
============== 170 passed, 471 deselected, 2 warnings in 18.00s ===============
636 passed, 5 deselected, 8 warnings in 47.63s
========== 4 passed, 1 skipped, 636 deselected, 2 warnings in 15.57s ==========
```

파일별 src 라인/브랜치 커버리지 원문:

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
src\setlister\pipeline\assisted_review.py               101      0     42      0   100%
src\setlister\pipeline\build_catalog_index.py            83      0     16      0   100%
src\setlister\pipeline\build_reference_db.py             28      0      2      0   100%
src\setlister\pipeline\compare_audio.py                  18      0      0      0   100%
src\setlister\pipeline\evaluate.py                       42      0     12      0   100%
src\setlister\pipeline\experiment_tracking.py           102      0     20      0   100%
src\setlister\pipeline\label_review.py                   90      0     38      0   100%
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
TOTAL                                                  2400      0    448      0   100%
```

| AC | 확인 | 결과 |
|---|---|---|
|AC-1|test_assisted_review triage 경계/저점수/모델·창 충돌/유효성|통과|
|AC-2|같은 파일 audit 재현/시간층/예산 검증, 실제 추론 전9개 고정|통과|
|AC-3|같은 파일 action 검증 및 합성 HTTP state/export/append/readback/400/403/404|통과|
|AC-4|3영상·86청크·83후보 실제 두 모델 실행/재개/오류 분리·vector 재계산·audio 삭제|통과|
|AC-5|합성 UI 네 판정·교정·복원·저장 오류·모바일/테마, 실제8/2/73 화면|통과|
|AC-6|원본 SHA/legacy 보존·assisted scope·MLflow 무정답 Dataset/recorded trace·CODE feedback·백업|통과|

계약 대조: 순수 DTO/triage는 MLflow/torch/웹 의존이 없고 Any/맨 컬렉션/type ignore/도메인→API 의존이 없다.
앱 API/ERD/DB/프론트/lock 변경 없음. 앱 프론트 파이프라인은 미실행이며 scripts HTML은 Node syntax check와 브라우저로 검증했다.
합성 API/브라우저 네 판정·교정·재개·export·저장/초기 오류·audit·light/dark/375px 검증과 실제8/2/73 화면·콘솔 entry0 확인.
실제 정답 청취는 수행하지 않았다. auto_suggested/auto_deferred/user action/unsure/error 계보를 분리한다.
037 export가036 blind ReviewDocument로 검증되지 않는지도 확인했다.
MLflow 실제83 trace/무정답 Dataset/306 artifact SHA·추가 로그/코드33개·합성 CODE feedback4개를 대조했다.
F:/TrackSync/experiment-backups/20261121-124038-037: integrity ok·13run·1008파일 SHA 일치, 원본 audio 미복사.
기존036 packet/카탈로그/answers/configuration/Sony commit을 보존했다. E:/F: 물리 독립성과 타 호스트 복구는 미확인.
현재 검수8765·MLflow5050은 사용자용으로 유지한다. 실제 사용자 action은 합성 시험으로 만들지 않았다.
다음: 예외 간편 판정→보류 원인 진단·별도 독립 검증 설계→020 연결 결정. 037 Done은 간편 도구/자동 분석 완료이며
독립 서비스 정확도 확정·020/021·초기 요청된 서비스 연결 세 단계 전체 완료를 뜻하지 않는다.
