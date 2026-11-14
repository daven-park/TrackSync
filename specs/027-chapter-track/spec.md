---
id: "027"
title: 챕터 줄
status: In Progress
milestone: Post-MVP
domains: [TRK, EXP, UI, SEG]
prd: [FR-19, FR-11, FR-12, FR-16]
depends_on: ["012", "013", "014", "016", "026"]
---

# 027 챕터 줄

## 배경
W-75는 댓글의 `00:00 🎙️ 라이브 시작 및 오프닝`을 요구한다. 현재 `TrackRecord`에는 종류가 없고
`TrackForm`은 곡만 추가한다. `formatComment`도 모든 제목을 곡으로 취급한다. 026의 메모 흐름에 이어
같은 목록에 사용자가 추가하는 비노래 표식을 넣는다. 모델·학습 데이터는 필요 없다.

## 사용자 스토리
- 스트리머로서 오프닝·토크·마무리도 노래와 함께 시간순 댓글로 복사하고 싶다.

## 요구사항
- R1 (FR-19). `tracks.kind`는 `song`(기본) 또는 `chapter`, 기존 행의 의미는 song이다. 기존 StrEnum/_str_enum 패턴을 따른다.
- R2 (FR-19). 챕터는 trim 후 1~200자 제목 필수, artist/confidence null, method manual이다. 시각·메모 규칙은 012·026을 따른다.
- R3 (FR-11, FR-19). 조회/생성/부분 수정에 kind를 노출한다. 제목 없는 챕터·artist 있는 챕터·알 수 없는 kind는 422. 인증 401/소유권 404를 유지한다.
- R4 (FR-16). 정정 스냅샷에 kind를 포함하고 기계 트랙의 챕터 전환도 정정으로 기록한다.
- R5 (FR-19). 015는 song 후보만 만든다. 챕터는 보존하며 겹치는 노래 후보 생성을 막지 않는다.
- R6 (FR-11, FR-19). 기존 추가 동작 옆에 챕터 추가를 제공한다. 챕터 행은 🎙️로 구별하고 아티스트 입력 없이 수정·삭제한다.
- R7 (FR-12, FR-19). 댓글/TXT는 `시각 🎙️ 제목`을 노래와 함께 startTime순으로 출력한다. 메모는 026처럼 괄호로 붙인다.
- R8 (FR-19). 비노래 표식인 챕터는 곡 수·가창시간에 포함하지 않는다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 소유한 작업, When kind 없이/ song으로 트랙 생성, Then song이며 기존 동작 유지; When chapter로 생성, Then title trim, artist/confidence null, method manual, timeline에 kind 포함 | R1~R3 | integration |
| AC-2 | When chapter에 artist, 빈/누락/null 제목, 잘못된/null kind를 POST/PATCH, Then 422; 거부된 수정은 데이터·정정 불변 | R2, R3 | integration |
| AC-3 | Given 트랙, When PATCH kind 전환, Then 보낸 키만 적용하고 합친 값 검증; chapter는 manual/null confidence; kind 생략 시 유지 | R2, R3 | integration |
| AC-4 | Given 기계 song, When chapter 전환, Then before.kind song/after.kind chapter 스냅샷과 method/confidence 변화가 한 정정에 남음 | R4 | integration |
| AC-5 | Given 비인증/남의 작업, When chapter POST/PATCH/조회, Then 401/404 | R3 | integration |
| AC-6 | Given 챕터와 겹치는 singing, When 후보 재생성 두 번, Then 챕터 보존·song 후보 생성·중복 없음 | R5 | unit |
| AC-7 | Given 트랙 응답, When 프론트 가드, Then song/chapter 수용, 미지정/잘못된 kind 거절 | R1, R3 | unit |
| AC-8 | Given 추가 폼, When 챕터 추가 선택, Then 제목/시각만으로 kind chapter POST, 저장 중 비활성·오류 시 값 보존·성공 시 목록 반영; 곡 모드로 복귀 가능 | R6 | unit |
| AC-9 | Given chapter 행, When 보기/수정, Then 🎙️ 표시·아티스트 입력 없음·제목/메모 수정과 삭제는 기존 경로 | R6 | unit |
| AC-10 | Given chapter/song/후보 혼합, When formatComment, Then 시간순 🎙️ 제목 및 메모 출력, 제목 없는 후보 제외 | R7 | unit |
| AC-11 | Given chapter/song 혼합, When 결과 헤더 계산, Then 곡 수·가창시간은 song만 | R8 | unit |
| AC-12 | Given chapter/song 혼합 작업, When GET /jobs, Then trackCount는 song만 | R8 | integration |
| AC-13 | Given 실제 로그인, When 곡/챕터 추가 후 reload·챕터 수정·전체 복사·삭제, Then 저장 유지·🎙️ 시간순 댓글·삭제 반영 | R3, R6, R7 | e2e |

## 계약
[contract.md](contract.md), [TRK](../../docs/contracts/domains/tracklist.md), [EXP](../../docs/contracts/domains/export.md).

## 데이터 변경
`tracks.kind` NOT NULL, 기본 song. StrEnum을 VARCHAR로 저장한다. 기존 데이터의 의미는 모두 song이지만
create_all은 기존 테이블에 열을 추가하거나 기존 행을 갱신하지 않는다. 마이그레이션 도구 없음.
사용자 DB는 수정하지 않으며 이 제약을 보고한다. 테스트는 메모리 DB/전용 e2e DB만 쓴다.

## 결정 / 미결 사항
미결 사항: 없음. 사용자 지시대로 무인 진행하며 다음을 결정했다.
- 지시된 확정안: kind song/chapter·StrEnum/_str_enum, chapter 제목 필수/artist·confidence null/method manual, 수동 추가만, API kind와 422, 스냅샷 kind, 🎙️ 행/댓글, Post-MVP·의존성은 그대로 반영.
- PATCH 종류 전환 허용: kind를 PATCH에 노출하라는 요구를 실제 전환으로 해석. artist는 자동 삭제하지 않고 명시적 null을 요구하여 입력 실수를 422로 알린다. 기존 제목 없는 후보는 제목도 함께 보내야 한다.
- 기계→챕터는 method manual·confidence null로 정규화하며 변경 전 method 기준으로 정정 기록: 챕터 불변식과 016의 학습 기록을 함께 유지한다. chapter→song은 manual/null을 유지한다. UI 전환 선택기는 범위 밖이다.
- 챕터는 후보 생성을 막지 않음: 토크 표식의 시점이 노래 구간 안에 있어도 노래 후보를 잃으면 안 된다.
- 챕터는 곡 수·가창시간에서 제외: 비노래 표식의 의미에 맞춘다. 후보 song은 기존처럼 곡 수에 포함한다.
- 폼은 모드 버튼 `트랙 추가`/`챕터 추가`와 기존 저장 버튼 `추가`를 재사용: 중복 폼·요청 로직을 만들지 않는다. 모드 변경 때 입력·오류를 초기화한다.
- 챕터도 endTime·note 허용: 공통 시간/메모 규칙 재사용. CSV 열/파일명은 유지하며 챕터도 한 행으로 포함, CSV에 kind·🎙️를 새로 넣지 않는다(댓글 요청 범위).
- FR-19 추가: PRD에 비노래 표식 요구가 없어 문서에 먼저 기록한다.

## 범위 밖
- 자동 챕터 감지, 플레이어 동기화, UI 종류 변환, CSV 새 열, 사용자 DB 마이그레이션 실행.

## 검증 기록
spec-verify가 채운다.
