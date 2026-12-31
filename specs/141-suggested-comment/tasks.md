# 141 태스크

공통 VERIFY: `frontend/`에서 `pnpm lint && pnpm typecheck && pnpm test`(라인·브랜치·함수·구문 100%).
`any`·`@ts-ignore`·`as` 단언 추가 금지. 문서(`*.md`, `specs/`, `docs/`)는 고치지 않는다. 새 의존성 금지. 백엔드는 바꾸지 않는다.
`pnpm test`가 전체 실행에서 시간 초과로 1~2개만 실패하면 그 파일을 단독으로 3번 돌려 통과하면 간헐로 본다(보고서에 적는다).

| AC | 태스크 |
|---|---|
| AC-1, AC-2 | T1 |
| AC-4 | T2 |
| AC-3 | T3 |
| AC-5 | T4 |
| AC-6, AC-7 | T5 |
| AC-8 | T6 |
| AC-6 (수정) | T7, T8, T9 |
| AC-9 | T1~T9 |

### T1 formatComment가 확신 높은 1위 추천 곡을 선택적으로 넣는다

- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — frontend/src/lib/export.test.ts — `describe("formatComment")` 안에 `it("adds a confident top suggestion for an untitled track when asked")`(contract 1절 예: 확정 곡 1 + 곡명 없는 트랙 3개(1위 0.956 / 1위 0.72 `lowConfidence: true` / 1위 `score` 없음). 4가지 형식 각각 기대 문자열을 직접 적는다. 0.956 트랙에 `note: "앵콜"`을 주면 ` (앵콜)`이 붙는다), `it("leaves untitled tracks out by default")`(옵션 없음·`{ includeSuggestions: false }` → 확정 곡 한 줄만), `describe("confidentSuggestion")`(제목 있음 → null, 추천 없음·빈 배열 → null, `score: null`·없음 → null, `lowConfidence: true` → null, 0.91·`lowConfidence: false` → 그 추천, 가수 빈 문자열이면 줄이 `시각 제목`)
- 수정 파일: frontend/src/lib/export.ts
- 커밋: `feat(export): add confident song suggestions to the comment on request`
- 메모: contract 1절의 타입·시그니처 그대로. 점수 기준값 숫자(0.8)를 코드에 쓰지 않는다 — `lowConfidence`만 본다. 기존 `formatComment` 테스트(이 파일 13~135줄)는 옵션 없이 부르므로 그대로 통과해야 한다. `toCsv`는 바꾸지 않는다. `ExportTrack.suggestions`는 선택 필드라 `shared-view.tsx`(19줄)는 고칠 필요 없다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 TXT 받기가 추천 곡 포함 여부를 따른다

- 담당: Codex
- AC: AC-4
- 테스트: unit — frontend/src/components/export-buttons.test.tsx — `it("downloads the suggested lines only when includeSuggestions is on")`(곡명 없는 트랙 1위 0.91 → `includeSuggestions` 켜면 TXT Blob 내용에 그 줄, 기본(없음)이면 없음. 이 파일의 기존 Blob 읽기 방식을 따른다). 켜져 있고 확정 곡이 없어도 추천 줄이 있으면 TXT 버튼이 활성이어야 한다
- 수정 파일: frontend/src/components/export-buttons.tsx
- 커밋: `feat(export): download the suggested lines when they are included`
- 메모: contract 2절. `includeSuggestions = false` 기본값. CSV 버튼은 그대로.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 댓글 카드에 "추천 곡 포함" 체크박스를 둔다(기본 켜짐)

- 담당: Codex
- AC: AC-3
- 테스트: unit — frontend/src/components/copy-card.test.tsx — `it("toggles the suggested songs")`(role `checkbox` 이름 `추천 곡 포함`, `checked` prop 반영, 클릭하면 `onIncludeSuggestionsChange(false)`, 클래스 `accent-secondary`); 기존 두 테스트(12·37·43줄 render)에 새 props(`includeSuggestions`·`onIncludeSuggestionsChange`)를 넣는다. unit — frontend/src/components/result-area.test.tsx — `it("includes confident suggestions in the preview until the box is unchecked")`(곡명 없는 트랙 1위 0.91 `별빛/가수 A` → 처음 체크됨·`댓글 미리보기`에 `가수 A - 별빛`, 체크 해제 → 사라짐, 다시 체크 → 돌아옴)
- 수정 파일: frontend/src/components/copy-card.tsx, frontend/src/components/result-area.tsx
- 커밋: `feat(result): include suggested songs in the comment by default`
- 메모: contract 3절 마크업 그대로(`<select>` 아래, `CommentPreview` 위). `ExportButtons`에 `includeSuggestions`를 넘긴다. `result-area.test.tsx` 135줄 `applies the chosen format…` 등 기존 테스트의 트랙에는 추천이 없어 기대가 바뀌지 않는다 — 깨지면 그 테스트의 트랙에 추천이 있는지 확인. 수정 파일 2개: 상태(ResultArea)와 화면(CopyCard)이 한 동작.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 머리글 "타임스탬프 복사"에 확신 높은 추천 곡을 넣는다

- 담당: Codex
- AC: AC-5
- 테스트: unit — frontend/src/components/job-view.test.tsx — `it("copies confident suggestions from the header")`(358줄 `copies the tracklist from the header`를 본떠, 타임라인에 확정 곡 + 곡명 없는 트랙(`suggestions: [{ id: "a", title: "별빛", artist: "가수 A", score: 0.91, lowConfidence: false }]`, start 1690) → `writeText("00:14:32 윤하 - 사건의 지평선\n00:28:10 가수 A - 별빛")`)
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: `feat(result): copy confident suggestions from the header`
- 메모: contract 4절 한 줄. 기존 358줄 테스트는 그대로 통과.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 곡명 미확인 트랙에 가장 비슷한 추천 곡을 보인다

- 담당: Codex
- AC: AC-6, AC-7
- 테스트: unit — frontend/src/components/track-list.test.tsx — `it("shows the closest suggestion in place of 곡명 미확인")`(곡명 없는 트랙 4개: 1위 0.91 / 0.72 `lowConfidence: true` / 점수 없음 / 추천 `[]` → 행마다 `추천` 배지와 제목, `가수 A · 점수 0.91`, 흐린 블록(`opacity-60`)과 `가수 B · 점수 0.72 · 확신 낮음`, 점수 문구 없는 `가수 C`, 마지막은 `곡명 미확인`. `추천` 배지는 `rounded-full`·`border-secondary`·`text-xs`·`text-secondary`. 머리글 집계는 이 파일 범위 밖)
  - 기존 테스트 수정(같은 파일): 1위 곡 제목이 행과 라디오에 두 번 보이게 되므로 `getByText(<1위 제목>)`이 여러 개를 찾는다. **838줄 `screen.getByText("첫 곡").parentElement`**를 라디오 안에서 찾도록 바꾼다(`within(screen.getByRole("radio", { name: /첫 곡/ }).closest("label")!)` 대신 `as`·`!` 없이 — 예: `screen.getAllByText("첫 곡").at(-1)?.parentElement`). 309·857줄 테스트는 1위 제목을 `getByText`로 찾지 않아 그대로. 바꾼 줄은 보고서에 적는다.
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: `feat(result): show the closest suggestion for an untitled track`
- 메모: contract 5절 마크업 그대로(배지 클래스는 기존 `곡명 미확인` 배지와 같고 글자만 `추천`). 곡명 미확인 배지(279줄 근처)는 추천이 없을 때만. `추천 곡 N개` 펼치기·확정은 건드리지 않는다. `frontend/e2e/song-suggestions.spec.ts`(확정 흐름)와 `frontend/e2e/result-playback-toggle.spec.ts` 93~94줄(`곡명 미확인` 121개 — 그 트랙들은 추천이 없다)은 바꾸지 않는다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T6 e2e: 실제 백엔드로 추천 표시와 댓글 포함을 확인한다

- 담당: Codex
- AC: AC-8
- 테스트: e2e — frontend/e2e/suggested-comment.spec.ts — `test("shows the closest suggestions and adds confident ones to the comment")`(contract 6절)
- 수정 파일: 없음(테스트만)
- 유형: 확인 테스트 — T1~T5 이후 처음부터 통과한다. 가드 확인: T5의 블록을 잠시 지우면 `추천` 기대에서 실패하는지 한 번 보고 되돌린다(보고서에 적는다).
- 커밋: `test(e2e): cover suggested songs in the list and the comment`
- 메모: `frontend/e2e/song-suggestions.spec.ts` 시드 스크립트(`save_track_suggestions(session, track, songs, scores)` — 네 번째 인자가 점수 목록)와 `finishedJob`·콘솔 오류 수집을 따른다. 트랙 시작 10·20초. VERIFY는 공통 + `frontend/`에서 `pnpm exec playwright test e2e/suggested-comment.spec.ts e2e/song-suggestions.spec.ts`. 스크린샷은 `testInfo.outputPath`로 라이트 1280px, 다크 375px.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T7 fix: "확신 낮음"이 좁은 화면에서 두 줄로 나뉘지 않게 한다

- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/components/track-list.test.tsx — `shows the closest suggestion in place of 곡명 미확인`에 `확신 낮음` 조각이 `whitespace-nowrap` 클래스를 가진 요소라는 기대를 더한다(`getByText(" · 확신 낮음"`처럼 공백 포함 텍스트 매칭이 어려우면 `getByText(/확신 낮음/, { selector: "span" })`). 그 테스트의 `가수 B · 점수 0.72 · 확신 낮음` 전체 문자열 기대는 문자열이 두 요소로 나뉘므로 `toHaveTextContent`로 바꾼다. e2e — frontend/e2e/suggested-comment.spec.ts — `getByText("가수 D · 점수 0.72 · 확신 낮음", { exact: true })`는 요소가 나뉘어 안 맞으므로 블록 `p`를 `filter({ hasText: "가수 D · 점수 0.72 · 확신 낮음" })`로 찾고 흐림(`opacity-60`)은 그 부모에서 본다
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: `fix(result): keep 확신 낮음 on one line`
- 메모: contract 5절 마크업 한 곳만. VERIFY는 공통 + `frontend/`에서 `pnpm exec playwright test e2e/suggested-comment.spec.ts`.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T8 fix: "점수 0.72"도 좁은 화면에서 끊기지 않게 한다

- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/components/track-list.test.tsx — `shows the closest suggestion in place of 곡명 미확인`에 점수 조각(`/점수 0\.91/`, selector `span`)이 `whitespace-nowrap`이라는 기대를 더한다. 점수 없는 행에는 그 조각이 없다. 같은 파일의 다른 점수 기대(`점수 0.72` 등 라디오 목록 쪽)는 그대로. e2e — frontend/e2e/suggested-comment.spec.ts — 행 A의 `getByText("가수 A · 점수 0.91", { exact: true })`는 요소가 나뉘므로 T7과 같은 `filter({ hasText })` 방식으로 바꾼다
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: `fix(result): keep the suggestion score on one line`
- 메모: contract 5절 마크업. 2027-01-01 T7 화면에서 375px에 `점수`와 `0.72`가 다른 줄로 나뉨. VERIFY는 공통 + `frontend/`에서 `pnpm exec playwright test e2e/suggested-comment.spec.ts`.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T9 fix: 가수와 점수를 다른 줄로 나눈다

- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/components/track-list.test.tsx — `shows the closest suggestion in place of 곡명 미확인`의 기대를 contract 5절(T9) 마크업에 맞춘다: 가수 줄 `가수 A`(text-sm), 점수 줄 `점수 0.91`(text-xs, 두 조각 `whitespace-nowrap`), 낮은 점수 행은 점수 줄이 `점수 0.72 · 확신 낮음`(toHaveTextContent), 점수 없는 행은 점수 줄 없음, 흐림(`opacity-60`)은 블록 전체. e2e — frontend/e2e/suggested-comment.spec.ts — 행 A `가수 A`와 `점수 0.91`, 행 B `점수 0.72 · 확신 낮음`(hasText)로 바꾸고 흐림은 블록에서 본다
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: `fix(result): put the suggestion score on its own line`
- 메모: contract 5절 그대로. 라디오 목록 쪽(`추천 곡 N개` 안)의 `점수 0.72 · 확신 낮음` 표시는 바꾸지 않는다. VERIFY는 공통 + `frontend/`에서 `pnpm exec playwright test e2e/suggested-comment.spec.ts`. 다크 375px 스크린샷에서 가수·점수 줄이 중간에 끊기지 않는지 본다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT
