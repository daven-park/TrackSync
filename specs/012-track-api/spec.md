---
id: "012"
title: 트랙 API (조회·추가·수정·삭제)
status: In Progress
milestone: M2
domains: [TRK]
prd: [FR-11]
depends_on: ["005"]
---

# 012 트랙 API

## 배경
결과 화면에서 트랙리스트를 직접 만들고 고치려면 트랙을 저장할 곳과 API가 필요하다. 지금은 `tracks` 테이블도
엔드포인트도 없다. 이 스펙이 TRK 도메인의 첫 구현이다.

## 사용자 스토리
- 사용자로서 영상의 몇 분에 어떤 곡을 불렀는지 직접 추가하고, 틀린 것은 고치고 지우고 싶다.

## 요구사항
- R1. `tracks` 테이블 ([erd.md](../../docs/erd.md#tracks--012)). 목록은 시작 시각, 같으면 id 오름차순.
- R2. 트랙 추가: 시작 시각·곡명 필수, 끝 시각·아티스트 선택. `method=manual`, `confidence=null`. 201.
- R3. 트랙 수정: 보낸 필드만 바꾼다. 곡명은 null로 바꿀 수 없다. 끝 시각·아티스트는 null로 지울 수 있다.
- R4. 트랙 삭제: 204.
- R5. 검증은 [tracklist.md 불변식](../../docs/contracts/domains/tracklist.md#track)을 따르고 위반 시 422.
- R6. 남의 작업, 없는 작업, 그 작업에 속하지 않은 트랙은 404. 비로그인 401.
- R7. `GET /timeline`이 `tracks[]`를 준다.
- R8. `GET /jobs` 항목에 `trackCount`를 준다.
- R9. 트랙 로직은 `src/setlister/tracklist/` 패키지에 두고 라우터는 얇게 유지한다 (015·016이 재사용).

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 시작 시각이 뒤섞인 트랙 3개(같은 시각 2개 포함), When `list_tracks`, Then 시작 시각·id 순이다 | R1, R9 | unit |
| AC-2 | When `POST /jobs/{id}/tracks` `{startTime: 874, title: "사건의 지평선", artist: "윤하"}`, Then 201, `method: "manual"`, `confidence: null`, 저장된다 | R2 | integration |
| AC-3 | Given 곡명 없음 / `startTime < 0` / `endTime ≤ startTime` / `startTime ≥ 영상 길이` / 공백뿐인 곡명, Then 각각 422 (본문은 [계약](contract.md#422-에러-본문)) | R5 | integration |
| AC-4 | Given 트랙, When `PATCH` `{title: "To. X"}`, Then 곡명만 바뀌고 나머지는 그대로다 | R3 | integration |
| AC-5 | Given 트랙, When `PATCH` `{endTime: null}`, Then 끝 시각이 지워지고, `PATCH` `{title: null}`이나 결과적으로 `endTime ≤ startTime`이 되는 값은 422다 | R3, R5 | integration |
| AC-6 | When `DELETE`, Then 204이고 다시 조회되지 않는다 | R4 | integration |
| AC-7 | Given 남의 작업 / 없는 작업 / 다른 작업의 트랙 id / 비로그인, When POST·PATCH·DELETE, Then 404 / 404 / 404 / 401 | R6 | integration |
| AC-8 | Given 트랙 2개, When `GET /timeline/{id}`, Then `tracks`가 정렬 규칙대로 계약 필드와 함께 온다 | R7 | integration |
| AC-9 | Given 트랙 2개인 작업, When `GET /jobs`, Then 그 작업의 `trackCount`가 2다 | R8 | integration |

## 계약
[contract.md](contract.md). 도메인: [tracklist.md](../../docs/contracts/domains/tracklist.md).

## 데이터 변경
`tracks` 테이블 추가 (ERD 반영됨). 새 테이블이라 기존 로컬 DB도 시작 시 `create_all`로 자동 생성된다 (기존 테이블의 컬럼 변경 없음).

## 범위 밖
- 정정 기록 (016), 후보 트랙 생성 (015), 화면 (013)
- 챕터·메모·장르 (Post-MVP)

## 미결 사항
없음.

## 검증 기록
