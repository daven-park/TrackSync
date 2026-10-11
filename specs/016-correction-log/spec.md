---
id: "016"
title: 정정 기록 (기계 트랙을 사람이 고친 내역)
status: In Progress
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
- R5. 기록은 트랙 변경과 같은 세션·같은 트랜잭션이다 — 검증이 실패하면(422) 아무것도 쓰지 않고, 기록을 쓰다 실패하면 트랙 변경도
  함께 취소된다.
- R6. 값이 실제로 바뀌지 않은 수정(`PATCH {}`, 같은 값 재전송)은 기록하지 않는다 — 전후가 같은 기록은 라벨이 아니라 잡음이다.
- R7. 트랙이 지워지면(사용자 삭제든 시스템 삭제든) 그 트랙을 가리키던 모든 정정 기록의 `track_id`를 같은 트랜잭션에서
  NULL로 만든다. SQLite는 지운 행의 id를 재사용하므로(`tracks`에 AUTOINCREMENT 없음), 안 그러면 기록이 나중에 생긴
  **다른** 트랙을 가리킨다. 외래 키 `ON DELETE SET NULL`에 기대지 않고 `tracklist` service가 직접 한다.
- R8. 시스템이 후보를 지우는 일(015 `replace_candidate_tracks`)은 사용자 정정이 아니므로 `delete` 기록을 만들지 않는다. 다만 R7은
  적용된다 — 사용자가 시각만 고친 뒤 재생성으로 지워진 후보의 `update` 기록은 `track_id = null`, `source_id` 유지로 남는다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 정정 기록, When 저장 후 읽으면, Then 값이 보존되고 `track_id`는 null일 수 있다 | R1 | unit |
| AC-2 | Given `segment` 트랙, When `PATCH {title}`, Then `update` 기록 1개, `before.title = null`, `after.title = 새 곡명`, `user_id`가 요청자다 | R2 | integration |
| AC-3 | Given `segment` 트랙, When `DELETE`, Then `delete` 기록 1개, `after_json = null`, `track_id = null`, `source_id`가 남는다 | R3 | integration |
| AC-4 | Given `manual` 트랙, When 수정·삭제, Then 기록이 생기지 않는다 | R4 | integration |
| AC-5 | Given `segment` 트랙, When 검증에 실패하는 `PATCH`(422), Then 기록이 생기지 않는다 | R5 | integration |
| AC-6 | Given `segment` 트랙, When 값이 바뀌지 않는 `PATCH {}`, Then 기록이 생기지 않는다 | R6 | integration |
| AC-7 | Given 정정 기록이 있는 `segment` 트랙, When `DELETE`, Then 이전 `update` 기록도 `track_id = null`이 되고 `source_id`는 남는다 | R7 | integration |
| AC-8 | Given 사용자가 시각만 고친 후보, When `replace_candidate_tracks`가 그 후보를 지우면, Then 그 `update` 기록은 `track_id = null`·`source_id` 유지이고 `delete` 기록은 생기지 않는다 | R7, R8 | unit |
| AC-9 | Given 정정된 후보가 재생성으로 지워지고, When 새 트랙이 같은 id를 받으면, Then 옛 정정 기록은 그 트랙을 가리키지 않는다 | R7 | unit |
| AC-10 | Given `segment` 트랙, When 정정 기록 저장이 실패하면(수정·삭제 모두), Then 트랙은 바뀌지도 지워지지도 않는다 | R5 | unit |

## 계약
[contract.md](contract.md). 도메인: [tracklist.md](../../docs/contracts/domains/tracklist.md#trackcorrection).

## 데이터 변경
`track_corrections` 테이블 추가 (ERD 반영됨). 새 테이블이라 `create_all`이 기존 DB에도 만든다. 기존 `tracks` 스키마는 바꾸지 않는다
(AUTOINCREMENT를 붙이려면 테이블을 다시 만들어야 해서 R7의 애플리케이션 규칙으로 대신한다).

## 범위 밖
- 정정 데이터 조회 API·내보내기 CLI — 평가 스펙(ML 보류 021)에서 필요해질 때
- 화면 변화 없음
- 작업(sources) 삭제 — MVP에 없다 (업로드 용량 초과 413이 방금 만든 작업 행을 지우는 경로는 트랙·정정이 아직 없다)

## 미결 사항
없음.

## 검증 기록
