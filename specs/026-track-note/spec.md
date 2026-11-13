---
id: "026"
title: 트랙 메모
status: In Progress
milestone: Post-MVP
domains: [TRK, EXP]
prd: [FR-18]
depends_on: ["012", "013", "014", "016"]
---

# 026 트랙 메모

## 배경
와이어프레임 W-76은 댓글 미리보기 줄에 `(감동 레전드 구간 😭)` 같은 짧은 메모를 덧붙인다
([wireframe-analysis.md](../../docs/wireframe-analysis.md) W-76). 지금 `tracks` 테이블([db/models.py](../../src/setlister/db/models.py)의
`TrackRecord`)에는 그런 자유 텍스트 칸이 없고, 트랙 API([tracklist/schemas.py](../../src/setlister/tracklist/schemas.py),
[api/routers/tracks.py](../../src/setlister/api/routers/tracks.py))·편집 화면([track-list.tsx](../../frontend/src/components/track-list.tsx))·
댓글 내보내기([lib/export.ts](../../frontend/src/lib/export.ts)) 모두 `title`/`artist`/`confidence`/`method`만 다룬다.

이 스펙은 `artist`가 끝에서 끝까지 흐르는 경로를 그대로 따라가 `note`를 추가한다:
`db/models.py` → `tracklist/schemas.py`(요청 검증) → `tracklist/service.py`(저장) → `api/schemas.py`(`TrackOut`) →
`api/routers/tracks.py`(변경 없음, 통과만) → `frontend/src/lib/tracks.ts`(타입·가드·요청) →
`frontend/src/components/track-list.tsx`(행 편집) → `frontend/src/lib/export.ts`(댓글 줄).

## 사용자 스토리
- 스트리머로서 특정 구간이 왜 특별한지("감동 레전드 구간 😭") 짧게 남겨 두고, 그 메모가 유튜브 댓글에도
  그대로 보이길 바란다.

## 요구사항
- R1. `tracks.note` 칸 추가: nullable TEXT ([erd.md](../../docs/erd.md#tracks--012)).
- R2. 저장 전 앞뒤 공백을 지우고, 지운 결과가 빈 문자열이면 `null`로 저장한다. 지운 결과가 200자를 넘으면 422.
- R3. 트랙 추가(`POST`)·조회(`GET /timeline`의 `tracks[]`)·수정(`PATCH`) 모두 `note`를 주고받는다. 수정은
  보낸 키만 바꾸는 기존 규칙을 그대로 따른다(`note`를 안 보내면 그대로, `null`을 보내면 지운다).
- R4. 기계가 만든 트랙(`method != manual`)의 `note`가 바뀌면 다른 필드처럼 정정 기록(016)의 스냅샷에 반영된다.
- R5. 트랙 편집 화면(013)의 각 행에서 메모를 수정할 수 있다. 저장 메커니즘은 `artist` 칸과 같다(바뀐 키만
  `PATCH`, 지우면 `null`).
- R6. 메모가 있는 트랙은 보기 모드에서도 메모 텍스트가 보인다(적어 놓은 걸 다시 열지 않고 확인할 수 있어야
  한다).
- R7. 댓글 내보내기(014)에서 메모가 있는 트랙의 줄은 `시각 아티스트 - 곡명 (메모)` 형식으로 메모를 덧붙인다
  (아티스트 없으면 `시각 곡명 (메모)`). CSV·파일 이름 규칙은 바꾸지 않는다(이 스펙의 범위 밖).

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | When `POST /jobs/{id}/tracks` `{startTime, title, note: " 감동 레전드 구간 😭 "}`, Then 201이고 `note`는 앞뒤 공백이 지워진 값으로 저장된다 | R1, R2, R3 | integration |
| AC-2 | When `POST`/`PATCH`에 `note: "   "` (공백만), Then 저장된 `note`는 `null`이다 | R2 | integration |
| AC-3 | When `POST`/`PATCH`에 trim 후 201자 이상인 `note`, Then 422 (배열 `detail`, pydantic 검증) | R2 | integration |
| AC-4 | Given 트랙, When `PATCH {note: null}`, Then `note`가 지워지고 다른 필드는 그대로다. `note`를 안 보내면 그대로다 | R3 | integration |
| AC-5 | Given `method=segment`인 트랙, When `PATCH`로 `note`만 바꿈, Then 정정 기록(`before`/`after`의 `note`)이 남는다 | R4 | integration |
| AC-6 | Given 트랙 목록, When `GET /timeline/{id}`, Then 각 트랙의 `note`가 응답에 포함된다 | R3 | integration |
| AC-7 | Given 트랙 편집 화면에서 어떤 행을 "수정"으로 열면, Then 메모 입력칸이 있고 초기값은 그 트랙의 메모(없으면 빈 칸)다 | R5 | unit |
| AC-8 | Given 편집 중 메모만 바꾸고 "저장", Then `PATCH` 본문에 `note` 키만 있다(다른 칸을 안 건드렸으면) | R5 | unit |
| AC-9 | Given 메모 입력을 지우고 저장, Then `PATCH` 본문의 `note`는 `null`이다 | R5 | unit |
| AC-10 | Given 메모가 있는 트랙, Then 보기 모드에 그 메모 텍스트가 보인다. 메모가 없으면 아무것도 보이지 않는다 | R6 | unit |
| AC-11 | Given 메모가 있는 트랙과 없는 트랙이 섞인 목록, Then `formatComment` 결과에서 메모 있는 줄만 `(메모)`가 붙는다(아티스트 있음/없음 둘 다) | R7 | unit |
| AC-12 | Given 로그인 상태, When 트랙을 추가한 뒤 그 트랙의 메모를 적어 저장하고 "전체 복사", Then 클립보드 텍스트의 그 줄에 `(메모)`가 붙어 있다 | R5, R7 | e2e |

## 계약
[contract.md](contract.md). 도메인 계약: [tracklist.md](../../docs/contracts/domains/tracklist.md), [export.md](../../docs/contracts/domains/export.md).

## 데이터 변경
`tracks` 테이블에 `note TEXT NULL` 칸 추가 (ERD 반영됨). 기존 컬럼은 바뀌지 않는다 — 기존 로컬 DB는 시작 시
`Base.metadata.create_all`이 테이블을 새로 만들 때만 칸이 생기므로, 이미 있는 `tracks` 테이블에는 자동으로
반영되지 않는다(012 때와 같은 제약). 이 스펙은 `data/setlister.db`를 손으로 고치지 않는다 — 다음에 그 DB로
서버를 새로 받으면(마이그레이션 없음, 지금 프로젝트에 마이그레이션 도구가 없다) 칸이 없다는 점을 알리고
넘어간다.

## 범위 밖
- CSV 내보내기에 메모 열 추가 (요청된 범위는 댓글 포맷뿐).
- 트랙 "추가" 폼(`TrackForm`)에서 메모를 바로 입력하는 것 — 메모는 들어 보고 나서 다는 성격이라 편집에서만
  연다(수정 화면에서 바로 추가할 수 있어 실질적 제약은 아니다).
- 메모 글자 수 표시(카운터), placeholder 문구 외의 UI 꾸밈.
- 챕터 줄(W-75) — 027이 다룬다.

## 미결 사항
없음.

## 결정 (sdd 흐름이 사용자 대신 고른 것)
- **메모 추가는 편집(수정) 폼에만, 추가 폼에는 넣지 않음.** 지시받은 결정 범위가 "트랙 편집 화면에서 행마다
  수정 가능"으로 명시돼 있고, 메모는 보통 트랙을 만든 뒤에 다는 것이라 추가 폼까지 넓히지 않았다(YAGNI).
- **보기 모드에서도 메모를 보여줌.** 지시에는 없었지만, 적어 둔 메모를 매번 "수정"을 눌러야 확인할 수 있으면
  실용성이 없다 — `artist`를 보기 모드에 보여주는 기존 패턴과 같게 맞췄다.
- **CSV·파일 이름 규칙은 바꾸지 않음.** 지시가 명시적으로 "댓글 내보내기... 줄에 붙인다"라고만 했고 CSV는
  언급하지 않았다 — 범위를 넓히지 않았다(필요하면 다음 스펙에서 따로 다룬다).
- **메모 입력칸의 길이 제한 UI(글자 수 카운터)는 넣지 않음.** 서버 422(일반 "입력값을 확인해 주세요" 문구)로
  충분하고, `title`/`artist`도 같은 방식이라 패턴을 맞췄다.
- **메모 전용 422 한국어 문구는 추가하지 않음.** 메모 길이 초과는 pydantic 배열 `detail`(일반 검증 실패)이고,
  `lib/tracks.ts`의 기존 매핑 표는 도메인 규칙(`TrackValidationError`) 전용이라 거기에 새 항목을 넣을 이유가
  없다 — 기존에도 `title`/`artist` 길이 초과는 같은 일반 문구("입력값을 확인해 주세요")를 쓴다.
- **FR-18을 새로 추가.** PRD에 트랙 메모에 맞는 FR이 없어서 추가했다(CLAUDE.md: 문서가 기준, 구현 전에 고친다).

## 검증 기록
spec-verify가 채운다: 날짜, 커밋 범위, `N passed`, 커버리지, 수용 기준별 결과.
