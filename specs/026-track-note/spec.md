---
id: "026"
title: 트랙 메모
status: Done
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
- 날짜: 2026-11-14. 구현 범위: `1a3fada..58d5e8d`.
- 고정 파이프라인: ruff check/format, mypy 통과. unit `187 passed`, integration `141 passed`, 전체 `328 passed, 4 deselected` (라인·브랜치 100%). backend e2e `4 passed`.
- frontend lint/typecheck/build 통과. Vitest `27 passed (27)` 파일, `168 passed (168)` 테스트, 구문·브랜치·함수·라인 100%. Playwright `21 passed` (기존+026 20개, 임시 화면 확인 1개).
- 원문 로그·파일별 커버리지: `/tmp/setlister-026-backend.log`, `/tmp/setlister-026-backend-e2e.log`, `/tmp/setlister-026-frontend.log`, `/tmp/setlister-026-playwright.log`.

| AC | 실제 실행된 테스트 | 결과 |
|---|---|---|
| AC-1 | test_add_track_accepts_and_trims_a_note | 통과 |
| AC-2 | test_add_and_update_track_normalize_a_blank_note_to_null | 통과 |
| AC-3 | test_add_track_rejects_invalid_values[note too long], test_update_track_clears_optional_fields_and_rejects_invalid_results[note too long] | 통과 |
| AC-4 | test_update_track_sets_and_clears_a_note | 통과 |
| AC-5 | test_updating_a_machine_tracks_note_records_a_correction | 통과 |
| AC-6 | test_get_timeline_includes_tracks_in_order | 통과 |
| AC-7 | loads a track's note into the edit form | 통과 |
| AC-8 | saves only a changed note | 통과 |
| AC-9 | clears a note | 통과 |
| AC-10 | shows a track's note | 통과 |
| AC-11 | appends a note in parentheses when present | 통과 |
| AC-12 | copies a track's note in the exported comment | 통과 |

- 계약↔코드: nullable/trim/200자, POST/PATCH/GET, 부분 수정·정정 스냅샷·댓글·UI 문구 일치. ERD 다이어그램과 정정 필드 목록의 누락된 note도 보완. 금지 타입·상태 리터럴·역방향 의존·단일 구현 추상화 추가 없음.
- 화면: preview_start 도구가 없어 Playwright의 실제 전용 e2e 서버/세션/3초 무음 업로드를 사용(목 아님). 빈 상태→추가→메모 편집→저장→댓글 반영 확인. 라이트·다크 × 1280/375px 스크린샷 `/tmp/setlister-ui/026/{light,dark}-{1280,375}.png` 4장을 직접 열어 확인. 가로 넘침 없음, pageerror/console error 없음. 로딩/실패 분기는 기존 JobView·TrackList 테스트로 확인했으며 화면으로 별도 재현하지 않음.
- 사용자 DB 읽기 점검: sources 결과 0행, 미완료 없음. 사용자 DB 변경 없음. 기존 DB 컬럼 자동 추가는 지원하지 않음.
- T8: 확인 테스트(RED N/A, T1~T7 구현), GREEN/VERIFY, `58d5e8d`.

