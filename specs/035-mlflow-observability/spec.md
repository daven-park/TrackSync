---
id: "035"
title: MLflow Dataset·Trace·코드 평가 연결
status: In Progress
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

미실행.

