---
id: "016"
title: 정정 기록 (기계 트랙을 사람이 고친 내역)
status: Planned
milestone: M4
domains: [TRK]
prd: [FR-16]
depends_on: ["012", "015"]
---

# 016 정정 기록

## 배경
DESIGN.md 3장의 제품 전략: 사용자가 기계 결과를 고친 내역은 그대로 라벨 데이터가 된다. 구간 분류 후보(015)와
이후 곡 인식(ML)이 만든 트랙을 사용자가 고치거나 지울 때, 변경 전후를 남긴다. 모델과 무관하게 지금 만들 수 있다.

## 사용자 스토리
- 개발자로서 사용자가 기계 결과를 어떻게 고쳤는지 모아, 분류기·인식 모델을 평가하고 개선하고 싶다.

## 요구사항
- R1. `track_corrections` 테이블 ([erd.md](../../docs/erd.md#track_corrections--016)).
- R2. `method != manual` 트랙을 수정하면 `update` 기록(변경 전·후 전체 값)을 남긴다.
- R3. `method != manual` 트랙을 지우면 `delete` 기록(변경 전 값, `trackId = null`, `sourceId` 유지)을 남긴다.
- R4. 수동 트랙의 변경은 기록하지 않는다.
- R5. 기록은 트랙 변경과 같은 트랜잭션이다 — 트랙 변경이 실패하면 기록도 없다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 정정 기록, When 저장 후 읽으면, Then 값이 보존되고 `track_id`는 null일 수 있다 | R1 | unit |
| AC-2 | Given `segment` 트랙, When `PATCH {title}`, Then `update` 기록 1개, `before.title = null`, `after.title = 새 곡명`, `user_id`가 요청자다 | R2 | integration |
| AC-3 | Given `segment` 트랙, When `DELETE`, Then `delete` 기록 1개, `after_json = null`, `track_id = null`, `source_id`가 남는다 | R3 | integration |
| AC-4 | Given `manual` 트랙, When 수정·삭제, Then 기록이 생기지 않는다 | R4 | integration |
| AC-5 | Given `segment` 트랙, When 검증에 실패하는 `PATCH`(422), Then 기록이 생기지 않는다 | R5 | integration |

## 계약
[contract.md](contract.md). 도메인: [tracklist.md](../../docs/contracts/domains/tracklist.md#trackcorrection).

## 데이터 변경
`track_corrections` 테이블 추가 (ERD 반영됨).

## 범위 밖
- 정정 데이터 조회 API·내보내기 CLI — 평가 스펙(ML 보류 021)에서 필요해질 때
- 화면 변화 없음

## 미결 사항
없음.

## 검증 기록
