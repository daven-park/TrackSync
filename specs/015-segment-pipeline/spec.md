---
id: "015"
title: 구간 분류 파이프라인 (분류기 자리 + 저장·병합·트랙 후보)
status: Planned
milestone: M3
domains: [SEG, TRK, ING]
prd: [FR-14]
depends_on: ["003", "004", "012", "013"]
---

# 015 구간 분류 파이프라인

## 배경
청크 처리기(`ingest/orchestrator.py`의 `stub_processor`)는 아무것도 돌려주지 않는다. 노래 구간을 찾는 분류기
모델은 아직 정하지 않았지만(ML 보류 017·018), 분류기가 돌려줄 결과를 받아 저장·병합하고 트랙 후보로 만드는
부분은 모델과 무관하다. 이 스펙은 그 부분을 만들고, 분류기 자리는 계약([segmentation.md](../../docs/contracts/domains/segmentation.md))만 맞춘 스텁으로 둔다.

## 사용자 스토리
- 스트리머로서 노래 구간이 미리 트랙으로 잡혀 있으면 곡명만 채우면 되니 시간을 아낄 수 있다.

## 요구사항
- R1. 처리기는 청크 기준 `SegmentSpan` 목록을 돌려준다. `SegmentSpan`은 불변·피클 가능한 값(청크 기준 초, `SegmentLabel`, 신뢰도 0~1 또는 null, 모델 `이름@버전`)이고,
  경계에서 값이 검증된다. 프로덕션 기본 처리기(스텁)는 빈 목록이다. 처리기는 `ProcessPool`을 건너는 모듈 최상위 함수 형태를 그대로 지킨다.
- R2. 청크 처리 결과 스팬을 청크 시작 시각만큼 밀어 `segments`에 저장한다 (첫 처리와 재시작 후 재처리 경로 모두). DB는 메인 프로세스만 쓴다.
  같은 청크를 다시 저장하면 그 청크의 이전 구간을 바꾼다 (중복 없음).
- R3. 끝 상태 처리에서 같은 라벨 구간을 병합한다 (겹침·맞닿음·포함, 또는 간격 ≤ 2.0초). 신뢰도는 길이 가중 평균(한쪽이라도 null이면 null), 입력 순서는 상관없다.
- R4. 병합된 `singing` 구간 중 30초 이상마다 곡명이 빈 후보 트랙(`method=segment`)을 `tracklist` service로 만든다.
- R5. 다시 처리해도 후보가 중복되지 않는다. 곡명 없는 `segment` 후보는 다시 만들고, 곡명이 있는 트랙은 남기며 그 트랙과 겹치는 구간은 후보를 다시 만들지 않는다.
- R6. `GET /timeline`의 `segments`는 청크 목록 대신 구간 목록(라벨·신뢰도 포함)을 준다. 프론트엔드 가드도 구간 모양으로 바꾼다.
- R7. 결과 화면에서 곡명이 빈 트랙을 "곡명 입력 필요"로 강조하고 헤더에 "곡명 미정 N개"를 보여준다.
- R8. 끝 상태 처리 순서는 구간 병합 → 후보 → 끝 상태 결정(한 커밋) → [ML 020] → 오디오 정리(004)다. 재시작 재처리도 같은 `finalize_source`를 거친다.
- R9. 구간에 낸 모델의 `이름@버전`을 남긴다 (CONTRIBUTING.md 3.1).

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 청크 기준 스팬과 청크 시작 600초, When `to_source_spans`, Then 시작·끝이 600초씩 밀리고 라벨·신뢰도·모델은 그대로다 | R2 | unit |
| AC-2 | Given 같은 라벨의 스팬들, When `merge_segments`, Then 겹침·맞닿음·포함·간격 2.0초는 합쳐지고 간격 2.01초와 다른 라벨은 합쳐지지 않으며, 정렬되지 않은 입력도 같은 결과다 | R3 | unit |
| AC-3 | Given 합쳐지는 스팬들, When `merge_segments`, Then 신뢰도는 길이 가중 평균(한쪽이라도 null이면 null)이고 모델은 처음 나온 순서로 `+`로 이어진다 | R3, R9 | unit |
| AC-4 | Given `singing` 29초·30초 구간과 `humming` 40초 구간, When `candidate_spans`, Then 30초 `singing`만 남는다 | R4 | unit |
| AC-5 | Given `end ≤ start`·범위 밖 신뢰도·형식이 틀린 모델·모르는 라벨, When `SegmentSpan` 생성, Then 거절되고, 정상 값은 수정할 수 없고 피클로 왕복해도 같다 | R1 | unit |
| AC-6 | Given 가짜 처리기가 스팬을 돌려줌, When `process_chunks`, Then 청크 오프셋이 적용된 구간이 청크 번호·모델과 함께 저장되고, 실패한 청크는 구간이 없다 | R1, R2, R9 | unit |
| AC-7 | Given 청크의 이전 구간이 저장돼 있음, When 같은 청크를 다시 저장, Then 그 청크의 이전 구간만 새 구간으로 바뀌고 다른 청크(시간이 겹치는 것 포함)의 구간은 그대로다 | R2 | unit |
| AC-8 | Given 청크 겹침 구간에 같은 노래가 두 번 저장됨, When 끝 상태 처리, Then 구간이 하나로 병합돼 저장된다 | R3 | unit |
| AC-9 | Given 병합된 `singing` 구간 2개(40초, 20초), When 끝 상태 처리, Then 40초 구간 하나에 대해 `title=null`·`method=segment` 후보 트랙이 생기고 끝 상태와 같은 커밋이다 | R4, R8 | unit |
| AC-10 | Given 후보 2개 중 하나에 사용자가 곡명을 넣음, When 같은 작업을 다시 끝 상태 처리, Then 곡명 없는 후보는 1개이고 곡명 넣은 트랙은 그대로이며 구간도 늘지 않는다 | R5 | unit |
| AC-11 | Given 재시작 후 일부 청크만 남은 작업, When `reprocess_sources`, Then 남은 청크만 다시 돌고 구간·후보에 중복이 없다 | R2, R5, R8 | unit |
| AC-12 | Given 기본 처리기(스텁), When 업로드 작업 처리, Then 구간·후보가 없고 작업은 `done`이다 | R1 | unit |
| AC-13 | Given 저장된 구간, When `GET /timeline/{id}`, Then `segments`가 `{startTime, endTime, label, confidence}` 시각순이다 | R6 | integration |
| AC-14 | Given 타임라인 본문의 `segments`, When `JobView`가 읽음, Then 구간 모양이면 통과하고 라벨·숫자가 틀리면 "작업 상태를 불러오지 못했어요"다 | R6 | unit |
| AC-15 | Given 곡명 없는 트랙 2개, Then 그 행에 "곡명 입력 필요"가 보이고 헤더에 "곡명 미정 2개"가 보인다 | R7 | unit |

## 계약
[contract.md](contract.md). 도메인: [segmentation.md](../../docs/contracts/domains/segmentation.md), [tracklist.md](../../docs/contracts/domains/tracklist.md).

## 데이터 변경
`segments` 테이블 추가 (`chunk_index`·`model` 열 포함, ERD 반영됨). 새 테이블이라 기존 DB는 `create_all`이 채운다 — 기존 테이블(`tracks` 등)은 바뀌지 않는다.

## 범위 밖
- **실제 분류기 모델 (ML 보류 017·018)** — 이 스펙 이후에도 프로덕션은 후보가 생기지 않는다. 그게 정상이다.
- 파형·구간 시각화, BGM 비율 통계 (Post-MVP)

## 미결 사항
없음.

## 검증 기록
