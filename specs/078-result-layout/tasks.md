# 078 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(DESIGN.md 11장 "분석 결과" 행)는 스펙 정의 커밋 `7c211f8`에서 갱신했다. `담당: Claude` 태스크는 없다.
- 프런트만 바뀐다. VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`
  (Node 22: 명령 앞에 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`). e2e를 고치는 태스크(T3·T12·T13)는 해당 스펙 실행, T13은 전체 `pnpm --dir frontend test:e2e`도.
- 값·문구·클래스·아이콘 이름은 [contract.md](contract.md)에서 **그대로 복사**한다. 색은 토큰 클래스만(`no-color-literals.test.ts`), 버튼 클래스는 `ui.ts` 상수(`ui-classes.test.ts`).
- 아이콘 확인: 이름으로 찾은 요소 안 `svg[aria-hidden="true"]`가 not null. 아이콘이 이름을 바꾸지 않는지는 정확한 이름으로 찾아 확인한다.
- 접근 가능한 이름은 계약이 바꾸라고 한 것 말고는 바꾸지 않는다. 기존 e2e 셀렉터: 영역 "분석 결과"·"작업 요약"·"트랙 목록"·"영상 플레이어"·"진행 상황",
  버튼 "전체 복사"(페이지에 하나뿐이어야 한다 — strict 모드)·"챕터 추가"·"{곡} 수정"·"{곡} 삭제", 폼 "트랙 추가"·"챕터 추가", 라벨 "시작 시각", 글자 "재생 중"(`exact`).

## 기존 테스트 변경
- T2: `frontend/src/components/comment-preview.test.tsx`의 복사 동작 테스트(`:56` 근처 "전체 복사" 클릭·`role="status"`·`text-tertiary`·`:83` 타이머 0)는 새 `copy-button.test.tsx`로 옮겨
  토스트 클래스(`fixed`)를 확인하게 바꾼다. 옮긴 뒤 comment-preview 쪽은 T7에서 정리한다(이 태스크에서는 comment-preview.test.tsx의 상태 클래스 기대만 토스트에 맞게 고쳐도 된다).
- T3: `frontend/src/components/result-header.test.tsx:15`·`:46`의 `"4시간 12분"` → `"영상 길이 4시간 12분"`; `frontend/src/components/job-view.test.tsx:179` 같은 기대 → `"영상 길이 4시간 12분"`;
  `frontend/e2e/thumbnail.spec.ts:33-34`의 `120px`·`68px` → `160px`·`90px`(헤더 썸네일이 커진다, R2). 같은 파일의 375px 확인(`:35` 이후)은 뜻 그대로 두고 숫자만 맞춘다.
- T5: `frontend/src/components/video-player.test.tsx`의 모든 `nowPlayingLabel={…}` prop을 지우고, `:43-46`의 겹침 글자 테스트는 "NOW PLAYING이 없다"로 바꾼다. `:101`의 rerender는 prop만 지운다.
- T7: `frontend/src/components/comment-preview.test.tsx:13`(제목 "유튜브 댓글용 타임스탬프" → "유튜브 댓글 미리보기"), `:24`·`:38`·`:42`·`:56` 이후("전체 복사" 버튼 기대 → 버튼 없음; 복사 동작은 T2·T6에서 검사).
- T9: `frontend/src/components/track-list.test.tsx:124-126` — `ul`이 `CARD`·`divide-y`를 갖는다는 기대 → 각 `li`가 카드(재생 중은 `border-secondary`·`bg-primary-container/25`, 아님은 `CARD`).
- T12: `frontend/src/components/result-area.test.tsx:52`(h2 "트랙"은 그대로 있되 트랙 카드 안). T5에서 지운 재생 중 기대를 영역 "지금 재생 중" 안의 "#n NOW PLAYING"·제목("미정" → "곡명 미정")으로 다시 넣는다.
  `frontend/e2e/video-player.spec.ts:77` `getByText("NOW PLAYING — 사건의 지평선")` → 영역 "지금 재생 중"이 "NOW PLAYING"과 "사건의 지평선"을 포함;
  `:104-106`("h2 + *" 안에 트랙 추가 폼 = 빈 플레이어 칸 없음) → 영역 "분석 결과"에 `lg:grid-cols` 클래스가 없고 영역 "지금 재생 중"이 없다(업로드는 한 열, R3).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T3 |
| AC-3 | T3 |
| AC-4 | T12 |
| AC-5 | T12 |
| AC-6 | T4, T12 |
| AC-7 | T5 |
| AC-8 | T6, T8, T12 |
| AC-9 | T9 |
| AC-10 | T10 |
| AC-11 | T11 |
| AC-12 | T7 |
| AC-13 | T2 |
| AC-14 | T13 |
| AC-15 | T3, T12, T13 (VERIFY와 spec-verify) |
| AC-16 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-17 | T14, T15, T16, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 결과 화면 본문이 넓은 폭을 쓴다
- 담당: Codex
- AC: AC-1
- 테스트: unit — frontend/src/components/job-view.test.tsx (`it("uses the wide page width", …)`: 렌더한 `main`이 `max-w-6xl`이고 `max-w-3xl`이 아니다)
- 수정 파일: frontend/src/components/job-view.tsx
- 메모: 계약 "화면 구조"의 `main` 한 줄. 다른 것은 바꾸지 않는다.
- 커밋: feat(ui): widen the result page
- [x] RED (max-w-3xl)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (5c545bb)

### T2 복사 성공 알림이 화면 아래 토스트로 뜨고 버튼에 아이콘을 붙일 수 있다
- 담당: Codex
- AC: AC-13
- 테스트: unit — frontend/src/components/copy-button.test.tsx (새 파일. `it("shows a toast after copying and hides it after two seconds", …)`: 성공 시 `role="status"` "클립보드에 복사했어요"가 `fixed`·`bottom-6`·`left-1/2` 클래스와 `svg[aria-hidden]`를 갖고 2초 뒤 사라짐, 실패 시 버튼 옆 `role="alert"` 유지;
  `it("puts the given icon before the label", …)`: `icon={Copy}`를 주면 버튼(정확한 이름 = label) 안에 `svg[aria-hidden]`, 안 주면 없음), frontend/src/components/comment-preview.test.tsx (기존 상태 클래스 기대만 토스트에 맞춤)
- 수정 파일: frontend/src/components/copy-button.tsx
- 메모: 계약 "복사 버튼". 클립보드는 기존 comment-preview.test.tsx가 `lib/clipboard`를 흉내 내는 방식을 따른다. 타이머는 `vi.useFakeTimers()`.
- 커밋: feat(ui): show copy success as a toast
- [x] RED (토스트 클래스·아이콘 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3a3c1ae)

### T3 헤더 카드가 큰 썸네일·길이 배지·아이콘 통계 줄을 보인다
- 담당: Codex
- AC: AC-2, AC-3, AC-15
- 테스트: unit — frontend/src/components/result-header.test.tsx (`it("shows a large thumbnail with a duration badge and icon stats", …)`: AC-2; `it("hides the thumbnail, badge and video length when unknown", …)`: AC-3), frontend/src/components/job-view.test.tsx, frontend/e2e/thumbnail.spec.ts (기존 기대 수정만)
- 수정 파일: frontend/src/components/result-header.tsx
- 메모: 계약 "헤더 카드" 트리. 아이콘 `ListMusic`·`Mic`·`Clock`·`Copy`(복사 버튼은 T2의 `icon` prop). "기존 테스트 변경" T3 항목. VERIFY에 `pnpm --dir frontend test:e2e e2e/thumbnail.spec.ts`.
- 커밋: feat(ui): redesign the result header card
- [x] RED (새 헤더 구조 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (795303d)

### T4 지금 재생 중 카드가 재생 중인 트랙 또는 안내를 보인다
- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/components/now-playing-card.test.tsx (새 파일. `it("shows the playing track with its number", …)`: track 제목 "사건의 지평선"·아티스트 "윤하", index 3 → 영역 "지금 재생 중"에 "#3 NOW PLAYING"·제목·아티스트, 타일 `svg[aria-hidden]`;
  `it("shows a hint before playback and a placeholder title", …)`: track null → "트랙을 누르면 그 시각부터 재생돼요", 제목 null 트랙 → "곡명 미정", 카드 안에 정확히 "재생 중"인 글자 없음)
- 수정 파일: frontend/src/components/now-playing-card.tsx
- 메모: 계약 "지금 재생 중 카드". `Track` 타입은 `@/lib/tracks`. 테스트용 트랙은 기존 track-list.test.tsx의 픽스처 모양을 따른다.
- 커밋: feat(ui): add a now playing card
- [x] RED (now-playing-card 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (216a0a4)

### T5 영상 플레이어가 겹침 글자 없이 칸 폭을 채운다
- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/components/video-player.test.tsx (`it("has no overlay and no width cap", …)`: 영역 "영상 플레이어" 안에 "NOW PLAYING" 없음, `max-w-2xl` 없음, `w-full` 있음), frontend/src/components/result-area.test.tsx (아래 메모의 기대 정리만)
- 수정 파일: frontend/src/components/video-player.tsx, frontend/src/components/result-area.tsx
- 메모: 계약 "영상 플레이어". `nowPlayingLabel` prop을 지우면 그 prop을 넘기는 `result-area.tsx`가 typecheck에서 깨지므로, result-area.tsx에서는 **`nowPlayingLabel={…}` 한 줄만** 지운다(그 밖은 T12).
  같은 이유로 result-area.test.tsx의 겹침 글자 기대(`:117`·`:123`·`:136`의 `getByText("NOW PLAYING — …")`)는 이 태스크에서 지운다 — 재생 중 표시는 T12가 영역 "지금 재생 중"으로 다시 검사한다.
  `:86`·`:140`의 "NOW PLAYING 없음" 기대는 그대로 통과한다. "기존 테스트 변경" T5 항목(video-player.test.tsx).
- 커밋: feat(ui): drop the player overlay and width cap
- [x] RED (NOW PLAYING 겹침 있음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (9f565c6)

### T6 복사 카드가 큰 전체 복사·내려받기·직접 곡 추가를 모은다
- 담당: Codex
- AC: AC-8
- 테스트: unit — frontend/src/components/copy-card.test.tsx (새 파일. `it("gathers the copy, download and add actions", …)`: 영역 "유튜브 댓글용 타임스탬프"에 제목·설명, "전체 복사"가 `BUTTON_PRIMARY_LG` 클래스와 `svg[aria-hidden]`, "TXT 받기"·"CSV 받기"·"직접 곡 추가" 버튼, "직접 곡 추가" 클릭 → `onAddTrack` 1회; `text`가 ""이면 "전체 복사" 비활성), frontend/src/components/export-buttons.test.tsx (두 버튼 안 `svg[aria-hidden]`, 바깥이 `contents`)
- 수정 파일: frontend/src/components/copy-card.tsx, frontend/src/components/export-buttons.tsx
- 메모: 계약 "복사 카드"·"내려받기 버튼". 아이콘 `Copy`·`Plus`·`Download`. 내려받기 동작 테스트는 기존 export-buttons.test.tsx 그대로 통과해야 한다.
- 커밋: feat(ui): add the copy card
- [x] RED (copy-card 없음·내려받기 아이콘 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (7184d21)

### T7 댓글 미리보기가 복사 버튼 없는 카드가 된다
- 담당: Codex
- AC: AC-12
- 테스트: unit — frontend/src/components/comment-preview.test.tsx (`it("shows the preview card with a hint and no copy button", …)`: 영역 "유튜브 댓글 미리보기", 제목 앞 `svg[aria-hidden]`, `pre` "댓글 미리보기" 또는 빈 안내, 안내 줄 글자, "전체 복사" 버튼 없음)
- 수정 파일: frontend/src/components/comment-preview.tsx
- 메모: 계약 "댓글 미리보기 카드". 이 컴포넌트를 쓰는 `result-area.tsx`는 그대로 둔다(T12). "기존 테스트 변경" T7 항목 — 복사 동작 테스트는 지운다(T2 copy-button.test.tsx·T6 copy-card.test.tsx가 대신한다).
  이 태스크 뒤 결과 화면에 "전체 복사"가 잠시 없다(T12에서 복사 카드가 들어온다). e2e는 T12·T13에서 돈다.
- 커밋: feat(ui): turn the comment preview into a card
- [x] RED (영역 "유튜브 댓글 미리보기" 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (5210a67)

### T8 트랙 추가 폼의 시작 시각 칸에 고정 id가 있다
- 담당: Codex
- AC: AC-8
- 테스트: unit — frontend/src/components/track-form.test.tsx (`it("gives the start input a fixed id", …)`: `getByLabelText("시작 시각")`의 `id`가 `ADD_TRACK_START_ID`이고 그 값이 "add-track-start")
- 수정 파일: frontend/src/components/track-form.tsx
- 메모: 계약 "트랙 추가 폼". 종류를 "챕터 추가"로 바꿔도 같은 칸이라 id가 유지된다.
- 커밋: feat(ui): give the add-track start input an id
- [x] RED (id 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3709a87)

### T9 트랙이 카드마다 재생 타일과 시각 칩으로 보인다
- 담당: Codex
- AC: AC-9
- 테스트: unit — frontend/src/components/track-list.test.tsx (`it("draws each track as a card with a play tile and a time chip", …)`: `onPlay`가 있으면 각 `li`가 `CARD` 클래스, 재생 블록(`role="button"`) 안 첫 자식 타일 `svg[aria-hidden]`, 시작 시각 칩 `font-mono`·`bg-surface-container`; 재생 중 `li`는 `border-secondary`·`bg-primary-container/25`이고 `border-outline-variant`·`bg-surface-container-lowest`가 없음;
  `it("has no play tile without a player", …)`: `onPlay` 없으면 타일 없음)
- 수정 파일: frontend/src/components/track-list.tsx
- 메모: 계약 "트랙 목록"의 목록·`li`·재생 블록·첫 줄(시각 칩·길이·재생 중). 아이콘 `Play`·`AudioLines`. 가창 점수는 T10, 아이콘 버튼은 T11. "기존 테스트 변경" T9 항목.
- 커밋: feat(ui): draw tracks as cards with a play tile
- [x] RED (divide 구조·li 카드 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (07f362c)

### T10 노래 점수가 있는 후보 트랙에 가창 점수가 보인다
- 담당: Codex
- AC: AC-10
- 테스트: unit — frontend/src/components/track-list.test.tsx (`it("shows the singing score only for valid confidences", …)`: confidence 0.874 → "가창 87%"(`text-tertiary`), null → "가창" 없음, 1.5·-0.1 → 없음)
- 수정 파일: frontend/src/components/track-list.tsx
- 메모: 계약 "트랙 목록"의 가창 점수. `Math.round(confidence * 100)`.
- 커밋: feat(ui): show the singing score on candidate tracks
- [x] RED ("가창 87%" 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (9057069)

### T11 트랙의 수정·삭제가 아이콘 버튼이다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/components/track-list.test.tsx (`it("uses icon buttons for edit and delete", …)`: "{곡} 수정"·"{곡} 삭제" 버튼의 보이는 글자가 ""(`textContent` 공백 제거 후)이고 `svg[aria-hidden]`가 있으며, 누르면 편집 폼("{곡} 편집")·삭제 확인 그룹이 열린다)
- 수정 파일: frontend/src/components/track-list.tsx
- 메모: 계약 "트랙 목록"의 수정·삭제 버튼. 아이콘 `Pencil`·`Trash2`. 삭제 확인 그룹 안의 "삭제"·"취소" 글자 버튼은 그대로(기존 테스트·e2e가 쓴다). 기존 테스트가 `getByText("수정")`처럼 보이는 글자로 찾으면 이름(`getByRole("button", { name: "… 수정" })`)으로 바꾼다.
- 커밋: feat(ui): use icon buttons for track edit and delete
- [x] RED (버튼 글자 "수정")  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (4b74ef4)

### T12 결과 영역이 유튜브 작업은 2단, 업로드 작업은 한 열로 놓인다
- 담당: Codex
- AC: AC-4, AC-5, AC-6, AC-8, AC-15
- 테스트: unit — frontend/src/components/result-area.test.tsx (`it("lays out a player column and an actions column for youtube jobs", …)`: AC-4 — 격자 클래스, 첫 칸 `lg:sticky`에 "영상 플레이어"·"지금 재생 중", 둘째 칸 자식 순서 복사 카드("유튜브 댓글용 타임스탬프") → h2 "트랙" 카드 → "유튜브 댓글 미리보기", 재생 중 트랙 순번 "#n NOW PLAYING";
  `it("stacks one column for uploads and focuses the add form", …)`: AC-5 — 격자 없음·플레이어/재생 중 없음·첫 자식이 복사 카드, "직접 곡 추가" 클릭 → "시작 시각" 칸에 포커스), frontend/e2e/video-player.spec.ts (기존 기대 수정만)
- 수정 파일: frontend/src/components/result-area.tsx
- 메모: 계약 "결과 영역". `scrollIntoView`는 jsdom에 없으니 테스트에서 `Element.prototype.scrollIntoView = vi.fn()`. "기존 테스트 변경" T12 항목(result-area.test.tsx·video-player.spec.ts).
  VERIFY에 `pnpm --dir frontend test:e2e e2e/video-player.spec.ts`. 8000·3000 포트가 쓰이고 있으면 STOPPED(끄지 않는다).
- 커밋: feat(ui): lay out the result page in two columns
- [x] RED (격자·한 열 구성 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (77c991c)

### T13 실제 서버로 업로드 결과 화면의 복사 카드·직접 곡 추가·토스트가 동작한다
- 담당: Codex
- AC: AC-14, AC-15
- 테스트: e2e — frontend/e2e/result-layout.spec.ts (새 파일. 업로드로 끝난 작업(`e2e/finished-job.ts`의 `finishedJob`)을 열어: 영역 "분석 결과" 안 순서 "유튜브 댓글용 타임스탬프" → "트랙 목록" → "유튜브 댓글 미리보기"; "직접 곡 추가" 클릭 → "시작 시각" 칸 포커스(`toBeFocused`);
  트랙 하나 추가 뒤 "전체 복사" 클릭 → `role="status"` "클립보드에 복사했어요" 보임(클립보드 권한은 기존 manual-tracklist.spec.ts 방식))
- 수정 파일: frontend/e2e/result-layout.spec.ts
  - 유형: 확인 테스트 — T2~T12 뒤 처음부터 통과한다. 가드 확인: "직접 곡 추가" 기대 이름을 한 글자 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`(AC-15). 포트가 쓰이고 있으면 STOPPED.
- 커밋: test(e2e): check the result layout actions
- [x] RED N/A (확인 테스트, 가드: "직접 곡 추가" → "직접 곡 추기" → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (60e50bd)

### T14 fix: 후보 트랙의 수정·삭제 버튼이 배지 때문에 다음 줄로 밀리지 않는다
- 담당: Codex
- AC: AC-17
- 테스트: unit — frontend/src/components/track-list.test.tsx (`it("lets the play block take the free width", …)`: 재생 블록(`role="button"`)이 `flex-1`·`min-w-0` 클래스를 갖고, `onPlay`가 없을 때의 정보 블록도 같은 클래스를 갖는다)
- 수정 파일: frontend/src/components/track-list.tsx
- 메모: 계약 "트랙 목록"의 재생 블록 줄(2026-12-04 설계 대조 점검). 1440px에서 "가창 87%"가 붙은 후보 카드만 버튼이 다음 줄로 내려갔다. 클래스만 바꾼다.
- 커밋: fix(ui): keep track actions beside a wide first line
- [x] RED (재생 블록에 flex-1 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3cb0eb3)

### T15 fix: 좁은 화면에서 헤더 길이 배지가 썸네일 위에 붙는다
- 담당: Codex
- AC: AC-17
- 테스트: unit — frontend/src/components/result-header.test.tsx (`it("keeps the thumbnail wrapper as wide as the thumbnail", …)`: 썸네일 감싸개(`img`의 부모)가 `self-start` 클래스를 갖는다)
- 수정 파일: frontend/src/components/result-header.tsx
- 메모: 계약 "헤더 카드"의 썸네일 감싸개 줄. 375px에서 감싸개가 카드 폭으로 늘어나 배지가 카드 오른쪽 끝에 붙었다.
- 커밋: fix(ui): pin the header duration badge to the thumbnail
- [x] RED (감싸개에 self-start 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (1613203)

### T16 fix: 복사 카드에 미리보기와 겹치는 설명이 없다
- 담당: Codex
- AC: AC-17
- 테스트: unit — frontend/src/components/copy-card.test.tsx (기존 설명 기대를 "없음"으로: 영역 "유튜브 댓글용 타임스탬프" 안에 "유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요"가 없다)
- 수정 파일: frontend/src/components/copy-card.tsx
- 메모: 계약 "복사 카드" 트리(설명 `p` 삭제). 같은 문장은 미리보기 카드 안내 줄에 남는다(comment-preview는 바꾸지 않는다).
- 커밋: fix(ui): drop the duplicated copy card description
- [x] RED (설명 문장 있음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (80ba2de)
