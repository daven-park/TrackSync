# 080 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(EXP 도메인 계약 형식 표, DESIGN.md 11장 "분석 결과" 행)는 스펙 정의 커밋 `04dc981`에서 갱신했다. `담당: Claude` 태스크는 없다.
- 프런트만 바뀐다. VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`
  (Node 22: 명령 앞에 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`). T7은 `pnpm --dir frontend test:e2e e2e/export-format-search.spec.ts`와 전체 `pnpm --dir frontend test:e2e`도.
- 값·문구·클래스는 [contract.md](contract.md)에서 **그대로 복사**한다. 형식 예 네 블록은 contract.md "형식 예"를 문자열로 그대로 옮겨 비교한다.
- `select` 값을 `CommentFormat`으로 좁힐 때 `as` 단언을 쓰지 않는다(`COMMENT_FORMATS.find((f) => f.value === value)`).
- 기존 e2e 셀렉터("전체 복사"·"트랙 추가"·"트랙 목록" 등)는 기본 형식·빈 검색어에서 그대로 통과해야 한다.

## 기존 테스트 변경
- T5: `frontend/src/components/copy-card.test.tsx`의 `<CopyCard …/>` 렌더에 `format="standard"`·`onFormatChange={vi.fn()}`를 더한다 — 새 필수 prop이라 typecheck가 깨진다. 기대값은 바꾸지 않는다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T5 |
| AC-3 | T5 |
| AC-4 | T4 |
| AC-5 | T2 |
| AC-6 | T3 |
| AC-7 | T3 |
| AC-8 | T6 |
| AC-9 | T7 |
| AC-10 | T7 (VERIFY와 spec-verify) |
| AC-11 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-12 | (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 댓글을 네 가지 형식으로 만든다
- 담당: Codex
- AC: AC-1
- 테스트: unit — frontend/src/lib/export.test.ts (`it("formats the comment in four styles", …)`: contract.md "형식 예"의 입력으로 네 형식 결과가 네 블록과 정확히 같고, 형식 생략 결과가 standard와 같다; `COMMENT_FORMATS`가 계약 표와 같다)
- 수정 파일: frontend/src/lib/export.ts
- 메모: 계약 "`lib/export.ts`". 기존 export.test.ts의 기본 형식 테스트는 그대로 통과해야 한다(기본값).
- 커밋: feat(ui): format the comment in four styles
- [x] RED (형식 인자 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (96d64d3)

### T2 검색어가 트랙의 곡명·아티스트와 맞는지 판단한다
- 담당: Codex
- AC: AC-5
- 테스트: unit — frontend/src/lib/tracks.test.ts (`it("matches a track by title or artist", …)`: AC-5의 경우들)
- 수정 파일: frontend/src/lib/tracks.ts
- 메모: 계약 "`lib/tracks.ts`".
- 커밋: feat(ui): match tracks against a search query
- [x] RED (함수 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (f188270)

### T3 트랙 목록이 검색어에 맞는 트랙만 그리고 편집은 전체 목록으로 돌려준다
- 담당: Codex
- AC: AC-6, AC-7
- 테스트: unit — frontend/src/components/track-list.test.tsx (`it("shows only matching tracks but saves the full list", …)`: AC-6 — 기존 편집 흐름(수정 → 저장, `updateTrack` 흉내는 이 파일의 기존 방식)으로 `onChange` 인자가 세 트랙;
  `it("says when no track matches", …)`: AC-7)
- 수정 파일: frontend/src/components/track-list.tsx
- 메모: 계약 "트랙 목록". 걸러진 목록은 `<ul>`을 그릴 때만 쓴다. `onDeleted`의 `onChange(tracks.filter(...))`도 전체 `tracks` 기준.
- 커밋: feat(ui): filter the track list by a query
- [x] RED (query 걸러내기 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (5d0fdb3)

### T4 TXT 받기가 고른 형식을 쓴다
- 담당: Codex
- AC: AC-4
- 테스트: unit — frontend/src/components/export-buttons.test.tsx (`it("downloads the TXT in the chosen format", …)`: `format="bracket"` → 내려받은 Blob 글자가 `[`로 시작하는 줄들; 기존 내려받기 흉내 방식 그대로)
- 수정 파일: frontend/src/components/export-buttons.tsx
- 메모: 계약 "내려받기 버튼". `format`을 생략한 기존 테스트는 그대로 통과.
- 커밋: feat(ui): download the TXT in the chosen format
- [x] RED (format 무시)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (750eaf8)

### T5 복사 카드의 댓글 형식 선택이 결과 화면의 미리보기·복사에 반영된다
- 담당: Codex
- AC: AC-2, AC-3
- 테스트: unit — frontend/src/components/copy-card.test.tsx (`it("offers the comment formats", …)`: `getByRole("combobox", { name: "댓글 형식" })`의 옵션 네 개 이름, 값 "standard" 선택, 바꾸면 `onFormatChange("title-first")`, 제목 줄이 `flex-wrap`·`justify-between`), frontend/src/components/result-area.test.tsx (`it("applies the chosen format to the preview and copy", …)`: 형식 "00:00 제목 / 가수" 선택 → `pre` "댓글 미리보기"가 곡명 먼저 형식, "전체 복사" 클릭 → 복사 흉내가 그 글자)
- 수정 파일: frontend/src/components/copy-card.tsx, frontend/src/components/result-area.tsx
- 메모: 계약 "복사 카드"와 "결과 영역"의 `format` 상태·`comment` 부분(검색칸은 T6). `CopyCard`에 필수 prop이 생기면 `result-area.tsx`가 바로 깨지므로 같은 태스크에서 연결한다.
  `ExportButtons`에 `format`을 넘긴다. "기존 테스트 변경" T5 항목. 복사 흉내는 result-area.test.tsx·copy-button.test.tsx가 쓰는 `lib/clipboard` 방식.
- 커밋: feat(ui): choose the comment format on the copy card
- [x] RED (형식 선택 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (2673887)

### T6 결과 화면의 검색칸이 트랙 카드를 거른다
- 담당: Codex
- AC: AC-8
- 테스트: unit — frontend/src/components/result-area.test.tsx (`it("filters the track cards with the search box", …)`: `getByRole("searchbox", { name: "트랙 검색" })`에 입력 → "트랙 목록" 안에 맞는 트랙만, 미리보기는 전체 그대로, 검색칸 앞 `svg[aria-hidden]`)
- 수정 파일: frontend/src/components/result-area.tsx
- 메모: 계약 "결과 영역"의 검색칸·`query`. 아이콘 `Search`. `job-view.tsx`는 바꾸지 않는다.
- 커밋: feat(ui): search tracks on the result page
- [x] RED (검색칸 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (6b0f7df)

### T7 실제 서버로 형식을 바꾸고 트랙을 검색한다
- 담당: Codex
- AC: AC-9, AC-10
- 테스트: e2e — frontend/e2e/export-format-search.spec.ts (새 파일. `finishedJob`으로 끝난 작업에 `addTrack`으로 두 곡을 넣고, 이름 "댓글 형식"에서 "[00:00] 가수 - 제목"을 고르면 `pre` "댓글 미리보기"의 첫 줄이 `[`로 시작; 검색칸 "트랙 검색"에 한 곡 이름을 넣으면 "트랙 목록"의 `listitem`이 1개이고 그 곡이다)
- 수정 파일: frontend/e2e/export-format-search.spec.ts
  - 유형: 확인 테스트 — T1~T6 뒤 처음부터 통과한다. 가드 확인: 기대 `listitem` 개수를 2로 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`(AC-10). 포트 8000·3000이 쓰이고 있으면 STOPPED(끄지 않는다).
- 커밋: test(e2e): change the comment format and search tracks
- [x] RED N/A (확인 테스트, 가드: listitem 2개 기대 → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (d439164)
