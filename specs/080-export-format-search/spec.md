---
id: "080"
title: 댓글 형식 선택 + 트랙 검색 (시안 _1 오른쪽)
status: Done
milestone: Post-MVP
domains: [UI, EXP]
prd: [FR-11, FR-12, FR-13, NFR-08]
depends_on: ["079"]
---

# 080 댓글 형식 선택 + 트랙 검색

## 배경
시안 `~/Downloads/tracksync_UI/_1`의 복사 카드에는 형식 선택(`[00:00] 가수 - 제목` ▾)이 있고, 트랙 목록 위에는 검색칸("곡 제목, 아티스트, 장르 검색…")이 있다.
지금은 댓글 형식이 `00:14:32 아티스트 - 곡명` 하나뿐이고(`lib/export.ts` `formatComment`), 4시간 방송에서 트랙이 많아도 찾을 방법이 없다.

코드에서 확인한 사실:
- `formatComment`는 미리보기·"전체 복사"·"타임스탬프 복사"(헤더)·"TXT 받기"가 함께 쓴다(`result-area.tsx`·`job-view.tsx`·`export-buttons.tsx`). 형식을 고르면 결과 영역의 미리보기·전체 복사·TXT가 같이 바뀌어야 한다.
- `TrackList`는 받은 `tracks`를 그대로 고쳐 `onChange`로 전체 목록을 돌려준다(`track-list.tsx`). **걸러진 목록을 넘기면 저장할 때 나머지 트랙이 사라진다** → 걸러내기는 `TrackList` 안에서 그릴 때만 한다.
- CSV는 이미 별도 "CSV 받기" 버튼이 있다(014). 형식 선택에는 넣지 않는다(백로그 행의 "CSV"는 이 버튼으로 이미 충족).
- 장르는 저장하지 않는다 → 검색은 곡명·아티스트만(시안의 "장르"는 뺀다).

## 사용자 스토리
- 스트리머로서 내 채널에서 쓰는 형식(대괄호, 곡명 먼저, 블로그용 목록)으로 바로 복사하고 싶다.
- 스트리머로서 트랙이 많을 때 곡명이나 가수로 바로 찾아 고치고 싶다.

## 요구사항
- R1. **형식.** `formatComment(input, format)`이 네 형식을 만든다: 기본 `00:14:32 아티스트 - 곡명`, 대괄호 `[00:14:32] 아티스트 - 곡명`, 곡명 먼저 `00:14:32 곡명 / 아티스트`,
  Markdown `- **00:14:32** 아티스트 - 곡명`. 아티스트 없음·챕터(`🎙️ 제목`)·메모(` (메모)`)·후보 제외·정렬 규칙은 기존과 같다. `format`을 생략하면 기본. (FR-12)
- R2. **형식 선택.** 복사 카드 제목 줄에 형식 선택(`select`, 이름 "댓글 형식")이 있고, 고른 형식이 결과 영역의 미리보기·"전체 복사"·"TXT 받기"에 같이 쓰인다.
  헤더의 "타임스탬프 복사"는 기본 형식 그대로다. (FR-12, FR-13)
- R3. **검색.** 트랙 카드의 목록 위에 검색칸(이름 "트랙 검색")이 있고, 입력하면 곡명·아티스트에 그 글자가 들어간(대소문자·앞뒤 공백 무시) 트랙만 보인다. 곡명 없는 후보는 검색 중엔 안 보인다.
  맞는 트랙이 없으면 "검색과 맞는 트랙이 없어요"를 보인다. 검색은 보이는 것만 바꾸고 편집·삭제·추가·재생은 전체 목록 기준이다. (FR-11)
- R4. **회귀.** 기본 형식 결과와 기존 이름·동작은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 4시간 영상의 트랙(윤하 - 사건의 지평선 872초, 아티스트 없는 "Sparks" 3940초, 메모 "레전드" 붙은 NewJeans - Hype Boy 1690초, 챕터 "오프닝" 0초, 후보 1개), When 네 형식으로 `formatComment`, Then contract.md "형식 예" 네 블록과 정확히 같고, 형식 생략은 기본과 같다 | R1 | unit |
| AC-2 | Given 복사 카드, Then 이름 "댓글 형식"인 `select`에 옵션 네 개(contract.md 이름)가 있고 기본이 선택되며, 바꾸면 `onFormatChange`가 그 값으로 불린다 | R2 | unit |
| AC-3 | Given 결과 영역, When 형식을 "곡명 먼저"로 바꾸면, Then 미리보기가 `00:14:32 사건의 지평선 / 윤하`처럼 바뀌고 "전체 복사"가 그 글자를 복사한다 | R2 | unit |
| AC-4 | Given 형식 "대괄호", When "TXT 받기", Then 내려받은 글자가 대괄호 형식이다 | R2 | unit |
| AC-5 | Given `matchesTrackQuery`, Then "윤하"·" 지평선 "·"YUNHA"(아티스트 "Yunha")는 맞고, 빈 검색어는 모두 맞으며, 곡명 null 트랙은 빈 검색어가 아니면 안 맞는다 | R3 | unit |
| AC-6 | Given 트랙 3개 목록과 `query` "hype", Then "Hype Boy" 카드만 보이고, 그 카드를 고쳐 저장하면 `onChange`가 **세 트랙 전체**(고친 것 포함)로 불린다 | R3 | unit |
| AC-7 | Given `query` "없는곡", Then "검색과 맞는 트랙이 없어요"가 보인다 | R3 | unit |
| AC-8 | Given 결과 영역, When 검색칸에 "sparks"를 넣으면, Then 트랙 카드에 Sparks만 보이고 미리보기·전체 복사는 모든 트랙 그대로다 | R3 | unit |
| AC-9 | Given 실제 프런트·백엔드와 트랙 두 개를 추가한 끝난 작업, When 형식을 "대괄호"로 바꾸고 검색칸에 한 곡 이름을 넣으면, Then 미리보기 첫 줄이 `[`로 시작하고 트랙 목록에 그 곡만 보인다 | R2, R3 | e2e |
| AC-10 | Given 기존 Playwright 스펙 전체, Then 셀렉터를 고치지 않고 통과한다 | R4 | e2e |
| AC-11 | Given 갱신된 문서, Then 내보내기 도메인 계약의 "유튜브 댓글 포맷"과 DESIGN.md 11장 "분석 결과" 행이 이 스펙과 같다 | R1~R3 | 문서 (spec-verify에서 확인) |
| AC-12 | Given 결과 화면을 라이트·다크 × 1440·375px로 봄(형식 선택·검색 중), Then 시안처럼 복사 카드 제목 줄 오른쪽에 형식 선택, 트랙 목록 위에 검색칸이 놓이고 375px 가로 스크롤이 없다 | R2, R3 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md). API 변경 없음.

## 데이터 변경
없음.

## 범위 밖
- 형식 선택 기억(새로고침 뒤 유지), 사용자 정의 형식, CSV를 형식 선택에 넣기(별도 버튼 유지), 장르 검색·"필터" 버튼, 헤더 "타임스탬프 복사"의 형식 따라가기.

## 미결 사항
없음. 결정(2026-12-04): 형식 네 가지(기본·대괄호·곡명 먼저·Markdown), 형식은 화면을 떠나면 기본으로 돌아간다, 검색은 곡명·아티스트만.

## 검증 기록
- 날짜: 2026-12-04. 커밋 범위: `eaa80b4..HEAD` (Codex 구현 커밋 7개 `96d64d3`~`d439164` + Claude 문서 커밋). 구현은 codex-relay(Codex gpt-6.1-sol medium), 검토·점검은 Claude. Codex STOPPED 0회.
- 백엔드(변경 없음, 회귀 확인): ruff·format(627 files)·mypy(77 files) 통과, unit `831 passed`, integration `200 passed`, 전체 `1031 passed, 8 deselected`,
  `TOTAL 3482 0 718 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`), e2e `8 passed`.
- 프런트엔드: lint·typecheck 통과, vitest `46 files, 308 passed`, 구문 736/736·분기 675/675·함수 212/212·라인 642/642(100%), build 통과, Playwright `35 passed`(기존 34 + export-format-search 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | export.test.ts "formats the comment in four styles" | 통과 |
| AC-2 | copy-card.test.tsx "offers the comment formats" | 통과 |
| AC-3 | result-area.test.tsx "applies the chosen format to the preview and copy" | 통과 |
| AC-4 | export-buttons.test.tsx "downloads the TXT in the chosen format" | 통과 |
| AC-5 | tracks.test.ts "matches a track by title or artist" | 통과 |
| AC-6·7 | track-list.test.tsx "shows only matching tracks but saves the full list", "says when no track matches" | 통과 |
| AC-8 | result-area.test.tsx "filters the track cards with the search box" | 통과 |
| AC-9 | e2e/export-format-search.spec.ts | 통과(확인 테스트, 가드: listitem 2개 기대 → 1 failed) |
| AC-10 | Playwright 전체 35개 | 통과(셀렉터 변경 없음) |
| AC-11 | EXP 도메인 계약 형식 표, DESIGN.md 11장 "분석 결과" 행 | 일치(`04dc981`) |
| AC-12 | 스크린샷 대조 | 통과(수정 없음) |

- 계약 대조: 형식 표·`COMMENT_FORMATS`·검색 규칙·문구 일치. `select` 값은 `as` 없이 `COMMENT_FORMATS.find`로 좁힌다. 검색칸은 `INPUT`의 `px-3`과 `pl-9`가 함께 있지만 실제 계산값 `padding-left: 36px`(`pl-9`가 이김)를 화면에서 확인했다.
  diff에 `any`·`@ts-ignore`·hex 색 없음. `agent_scope --range` 전 구간 통과.
- 태스크 작성 중 고친 것: `CopyCard`에 필수 prop을 더하는 태스크가 그 카드를 쓰는 `result-area.tsx`를 범위에 넣지 않아 typecheck가 깨질 뻔했다 → 형식 연결을 같은 태스크로 옮겼다(`7922345`, Codex에 넘기기 전).
- 화면 확인: 079와 같은 방식(e2e DB 업로드 작업 + `/timeline` 가로채기 + 플레이어 흉내)으로 형식 "[00:00] 가수 - 제목"을 고르고 검색 "ne"를 넣은 상태 포함 8장 — 가로 넘침 0px, 콘솔 오류 0.
  복사 카드 제목 줄 오른쪽에 형식 선택(375px에선 제목 아래), 트랙 목록 위 검색칸, 검색 중에도 미리보기는 전체 트랙. 임시 스크린샷 스크립트는 지웠다.
- 확인 못 함: 대괄호·Markdown 형식이 실제 유튜브 댓글에서 링크로 바뀌는지(유튜브 쪽 동작), Safari·Firefox의 `select`·`type="search"` 지우기 버튼 모양.
