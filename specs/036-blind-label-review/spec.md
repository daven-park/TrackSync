---
id: "036"
title: 독립 청취 라벨 검수와 평가 입력 봉인
status: Done
milestone: M4
domains: [REC, SEG]
prd: [FR-14, FR-15, NFR-04, NFR-10]
depends_on: ["034", "035"]
---

# 036 독립 청취 라벨 검수와 평가 입력 봉인

## 배경

사용자는 독립 라벨 검수→실제 SEG 기반 평가→020 서비스 연결의 세 단계를 요청했다.
새 공개영상3개62챕터는 현재 모두 unreviewed다. 챕터 제목이나 기존 모델 예측을 정답으로 승격하면
034 감사에서 지적한 편향을 되풀이한다. 현재 에이전트 도구는 방송 오디오 직접 청취를 지원하지 않는다.
036은 사람이 원본 영상을 재생해 검수할 화면과 입력 검증/봉인 도구를 완성한다.
실제 검수 완료·서비스 성능 검증·020 연결은 별개의 후속 게이트이며 도구 완료로 대체하지 않는다.

## 요구사항

- R1. 기존 candidate metadata·chapter 경계·400곡 카탈로그로 검수 packet을 만들고 입력 SHA와 packet SHA를 기록한다.
  예측·유사도·SEG 후보를 포함하지 않는다. 3개 영상은 개발 영상과 겹치지 않아야 한다. (FR-14, FR-15)
- R2. 사람은 챕터를 여러 구간으로 나눠 singing/talk/bgm/uncertain을 기록한다.
  singing은 catalog_song/out_of_catalog/unresolved를 명시한다. 토크/BGM은 not_applicable이다.
  NONE과 곡명을 못 정한 상태를 구별하고 uncertain/unresolved의 명시적 제외량을 보존한다. (FR-14, FR-15, NFR-10)
- R3. 필수 검수자·시간·독립 청취 선언·모델 예측 미열람 선언과 모든 챕터의 연속된 구간 범위를 검증한다.
  미검수·누락/중복·겹침/공백·범위 이탈·없는 catalog ID·부적절한 target·packet 불일치는 봉인을 거절한다. (FR-15, NFR-10)
- R4. 검수 화면은 원본 YouTube 시각 링크·카탈로그 수동 검색·구간 편집·초안 저장/불러오기를 제공한다.
  제목에서 정답을 자동 생성하지 않는다. 실제 오디오 청취 확인은 사람이 선언하며 자동 증명이라고 표시하지 않는다. (FR-14, FR-15)
- R5. 봉인 CLI는 검증 통과 후 입력 bytes를 해시별 보존하고 검수자/시간/선언/자료 hash와 예외 구간을 manifest로 남긴다.
  원본 카탈로그/후보/라벨은 수정하지 않고 오디오·비밀을 저장하지 않는다. MLflow에는 검수 입력 등록 run으로 구별한다. (NFR-04, NFR-10)
- R6. 후속 평가의 역할·거리·실제 SEG·분모·test 단일 사용·020 결정 게이트를 문서화한다.
  라벨을 받기 전 새 방송의 인식 점수를 조회하지 않고 독립 성능이나 서비스 연결 완료를 주장하지 않는다. (FR-14, FR-15, NFR-10)

## 수용 기준

| ID | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | Given 명시적 청취 검수와 catalog/챕터, When 검증, Then 유효 자료의 안정적 digest를 내고 NONE/uncertain을 구분한다 | R2,R3 | unit |
| AC-2 | Given 미검수/예측열람/변경packet/빠진 챕터/공백·겹침/불법 target·ID, When 검증, Then 봉인 거절이다 | R2,R3 | unit |
| AC-3 | Given 기존3영상·400곡, When packet 생성, Then62개 챕터·자료 SHA를 보존하고 예측/자동정답은 없다 | R1 | 실행 확인 |
| AC-4 | Given 검수 화면, When 초안 편집/수동곡선택/구간추가·삭제/저장·불러오기, Then 입력을 보존하며 실패 JSON은 오류를 보여준다 | R4 | 브라우저 실행 확인(합성 fixture) |
| AC-5 | Given 합성 검수 JSON, When seal, Then source bytes/packet/hash/manifest를 보존하고 미검수 실제62개는 봉인할 수 없다 | R5 | 실행 확인(합성 fixture, 실제 성능과 분리) |
| AC-6 | Given 후속 프로토콜·실제 검수 화면, Then calibration/test 역할과 검수 의존을 명시하고 현재 미검수0/62 상태가 표시된다 | R6 | 문서/실행 확인 |

## 범위

별도 scripts 검수 도구이며 TrackSync 앱 API/DB/프론트/의존성은 변경하지 않는다.
036 Done은 도구 완료다. 사람이 제출하지 않은 검수 기록·reviewer·시각을 만들어내지 않는다.
미검수 라벨을 사용한 모델 평가·020/021 자동 구현·외부 LLM 호출은 하지 않는다.
실제 라벨 검수자는 사용자 답변/검수 입력으로 정한다. 검수자 부재는 후속 실행의 입력 대기이며 도구 설계의 미결 사항은 아니다.

## 미결 사항

없음. 검수·서비스 승인에 필요한 입력은 후속 단계 게이트로 관리한다.

## 계약

[contract.md](contract.md). 앱 ERD/도메인 포트 변경 없음.

## 검증 기록

2026-11-18, `274ba22..c4deb28`. 모든 태스크 커밋 후 깨끗한 작업 트리에서 고정7단계를 실행했다.
ruff→format272파일→mypy58파일→unit→integration→coverage→e2e 전 단계 exit0.
E2E 전8000/3000/8099 비점유·실제 DB sources=[] read-only 확인. 기존 PANNs checkpoint 부재1개 skip.

```text
============== 420 passed, 175 deselected, 8 warnings in 12.07s ===============
=============== 170 passed, 425 deselected, 2 warnings in 8.35s ===============
590 passed, 5 deselected, 8 warnings in 27.62s
========== 4 passed, 1 skipped, 590 deselected, 2 warnings in 10.24s ==========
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
TOTAL                                                  2299      0    406      0   100%
```

| AC | 확인 | 결과 |
|---|---|---|
| AC-1 | valid review digest/explicit NONE/uncertain | unit 통과 |
| AC-2 |31가지 누락·편향·범위·target 오류| unit 통과 |
| AC-3 | 실제 packet 생성·SHA·역할·개발 영상 비중복 |62챕터/400곡|
| AC-4 | 합성 UI 직접 조작·JSON export/import·reload·dark/mobile | 통과 |
| AC-5 | 합성 seal/readback·실제 미검수 거절·재등록 방지 | 통과, 실제 라벨 등록 없음 |
| AC-6 | 실제 검수 화면과 docs/experiments.md 후속 게이트 | 확인 |

| 태스크 | RED / GREEN | 커밋 |
|---|---|---|
| T1 | import 실패 RED → 32 passed GREEN |29a1b76|
| T2 | N/A I/O 실행 → 실제 packet62/400 |c1aa3dc|
| T3 | N/A 브라우저 실행 → 합성 편집/입출력/복구·light/dark/375px |b4c1c4b|
| T4 | N/A I/O 실행 → 합성 seal/MLflow 사본2·실제 미검수 거절 |bd0c7d2|
| T5 | N/A 문서/실행 → 실제 검수 화면·후속 게이트 |c4deb28|

계약 대조: src는 MLflow/torch/웹 의존 없음. Any/맨 컬렉션/type ignore/불필요한 추상화 없음.
앱 API/ERD/프론트/pyproject/uv.lock 변경 없음. 앱 프론트 파이프라인은 이번에 재실행하지 않았다.
scripts 정적 검수 화면은 실제/합성 packet을 분리해 직접 검증했고 light/dark/375px·콘솔 error0을 확인했다.
실제 화면8765와 MLflow5050 유지, 합성8766 서버 종료. 실제 score 조회·020/021 구현은 하지 않았다.
backup F:/TrackSync/experiment-backups/20261118-072415: integrity ok·11run·259파일 SHA 대조.
browser localStorage 자체는 백업하지 않았다. 사용자는 JSON 저장으로 초안을 보존한다.
036 Done은 검수 도구 완료다. 실제 독립 라벨은 사용자 검수 JSON 대기이고 세 단계 전체 목표는 아직 완료가 아니다.
다음: 사용자 검수→봉인→후속 실제 SEG 평가 스펙/실행→결과 기반020 모델/거리/자동채움 조건 결정.
