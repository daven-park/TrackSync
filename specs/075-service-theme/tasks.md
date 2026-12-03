# 075 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 프런트와 문서만 바뀐다(백엔드·API·데이터 변경 없음). VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`
  (Node 22: `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`). 백엔드·전체 e2e는 spec-verify에서 돈다(중간에 한 번 e2e를 돌려 셀렉터 회귀를 일찍 본다).
- 값·클래스는 [contract.md](contract.md)를 그대로 쓴다. 다르게 하고 싶으면 계약을 먼저 고친다(스펙 정의 뒤 한 번 고침: 로고 테두리는 `ring-outline` 유지 — `logo.test.tsx`의 3:1 요구).
- 컴포넌트는 `components/ui.ts`(T4)의 상수를 가져다 쓴다. 작은 버튼은 `_SM` 상수. 클래스 문자열 비교는 `toHaveClass(...)`로 한다.
- **화면 변경 태스크의 테스트 범위**: 테스트는 AC가 정한 클래스(포커스 외곽선 `focus-visible:outline-secondary`, 선택 상태 `bg-primary-container`, 진행 바 `bg-secondary`)와
  그 태스크의 눈에 띄는 모양 클래스 한두 개(예: `rounded-xl`, `h-9`)를 고정한다. 여백·제목 크기 같은 순수 모양은 AC-16(spec-verify 스크린샷)이 확인한다.
- 버튼·링크·입력칸을 찾는 방법은 기존 테스트의 role·이름을 그대로 쓴다(접근 가능한 이름은 바꾸지 않는다).
- 글꼴 파일은 `orioncactus/pretendard` v1.3.9 릴리스의 `web/variable/woff2/PretendardVariable.woff2`와 `LICENSE.txt`를 그대로 복사한다(npm 의존성 없음).

## 기존 테스트 변경
- T3: `result-header.test.tsx`의 상태 색 기대값(진행 중 `text-primary` → `text-secondary`, 부분 완료 `text-secondary` → `text-warning`). 계약이 상태 색 역할을 바꿨다(R2).
- T1: `globals.test.ts`의 `STUDIO` 값 표와 필수 토큰 목록(`warning` 추가). 팔레트가 바뀐다.
- T7: `logo-asset.test.ts`의 색 집합. 로고 색이 바뀐다.
- T20: `fonts.test.ts`·`layout.test.tsx`의 `next/font/google` 목(`Plus_Jakarta_Sans` 제거) + `next/font/local` 목. 글꼴이 바뀐다.
- T21: `e2e/theme.spec.ts`의 기대값.
- 그 밖의 기존 테스트(`ring-outline`, `font-mono`, `tabular-nums`, role·이름)는 값이 아니라 규칙을 보므로 그대로 통과해야 한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T19 |
| AC-7 | T5, T6, T8, T9, T11, T12, T13, T14, T15, T16, T17, T18 |
| AC-8 | T20 |
| AC-9 | T7 |
| AC-10 | T5, T8, T9, T10 |
| AC-11 | T19 |
| AC-12 | T1 |
| AC-13 | T21 |
| AC-14 | (기존 Playwright 전체 — T19 뒤 중간 실행, spec-verify) |
| AC-15 | T22 |
| AC-16 | (스크린샷 — spec-verify) |

## 태스크

### T1 globals.css와 토큰 문서가 서비스 테마 값을 쓴다
- AC: AC-1, AC-12
- 테스트: unit — frontend/src/app/globals.test.ts ("uses the service palette values in the light and dark blocks", 필수 토큰에 `warning` 추가) + 기존 frontend/src/app/design-tokens-doc.test.ts (문서 사본 일치)
- 수정 파일: frontend/src/app/globals.css, docs/design/tokens-light.md, docs/design/tokens-dark.md (문서는 `design-tokens-doc.test.ts`가 같은 커밋에서 통과해야 해서 함께; 문서 머리말·타이포그래피·컨셉도 계약대로 쓴다)
- 커밋: feat(ui): switch the color tokens to the service theme
- 메모: 기대값은 contract.md 표를 테스트 안 객체로 옮겨 적는다(라이트·다크 각 25개; `surface`는 `background`와 같고 `on-background`는 `on-surface`와 같다).
- [x] RED (팔레트 값·warning 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 글자·짝·테두리 대비와 보라 대역 금지가 새 값에서 지켜진다
- AC: AC-2, AC-3
- 테스트: unit — frontend/src/app/globals.test.ts ("keeps text tokens at 4.5:1 on their surfaces and outlines at 3:1"에 `warning`을 더함, "has no purple or indigo token")
  - 유형: 확인 테스트 — T1 뒤에는 처음부터 통과한다(계약 값은 이 기준으로 골랐다). 가드가 잡는지 값 하나를 임시로 바꿔(`warning`을 `#fbbf24` → 라이트에 `#f59e0b`, `secondary`를 `#7c3aed`) 실패를 확인하고 되돌린다.
- 수정 파일: 없음 (테스트만)
- 커밋: test(ui): check warning contrast and the purple ban in the service theme
- [x] RED (확인 테스트; warning→#f59e0b·secondary→#7c3aed로 바꿔 대비·보라 가드 실패를 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 작업 상태 색이 진행 중 secondary, 부분 완료 warning이다
- AC: AC-4
- 테스트: unit — frontend/src/components/result-header.test.tsx ("colors each status word by its role" 기대값 변경; `JOB_STATUS` 클래스를 그대로 렌더링해 확인)
- 수정 파일: frontend/src/lib/job-status.ts
- 커밋: feat(ui): color job statuses by the service theme roles
- [x] RED (진행 중·부분 완료 색 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 공유 클래스 상수가 한 곳에 있고 모두 포커스 외곽선을 가진다
- AC: AC-5
- 테스트: unit — frontend/src/components/ui.test.ts ("gives every shared control class the focus outline and derives small buttons by size")
- 수정 파일: frontend/src/components/ui.ts (새 파일)
- 커밋: feat(ui): add the shared component class constants
- [x] RED (ui 모듈 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 사이드바 메뉴가 포인트 채움으로 현재 위치를 보이고 포커스 외곽선이 있다
- AC: AC-7, AC-10
- 테스트: unit — frontend/src/components/sidebar.test.tsx ("fills the current menu item with the accent and keeps a focus outline")
- 수정 파일: frontend/src/components/sidebar.tsx
- 커밋: feat(ui): fill the current menu item with the accent color
- [x] RED (현재 메뉴가 bg-primary)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 상단바 버튼이 공유 버튼 클래스를 쓴다
- AC: AC-7
- 테스트: unit — frontend/src/components/topbar.test.tsx ("styles the sign-out and sign-in buttons with the shared small button classes")
- 수정 파일: frontend/src/components/topbar.tsx
- 커밋: feat(ui): use the shared button classes in the top bar
- [x] RED (공유 작은 버튼 클래스 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 로고가 그라데이션 없이 검정·페리윙클·흰색만 쓴다
- AC: AC-9
- 테스트: unit — frontend/src/app/logo-asset.test.ts ("uses only the service colors without gradients and matches the design copy")
- 수정 파일: frontend/public/logo.svg, docs/design/logo.svg (두 파일은 같아야 한다; `Logo` 글자 크기 `text-lg font-bold tracking-tight`는 frontend/src/components/logo.tsx + logo.test.tsx로 같은 커밋에 포함)
- 커밋: feat(ui): redraw the logo in the service colors
- [x] RED (옛 로고 색 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 제출 패널의 탭·입력·버튼이 공유 클래스를 쓰고 선택 탭이 포인트 채움이다
- AC: AC-7, AC-10
- 테스트: unit — frontend/src/components/submit-panel.test.tsx ("fills the selected tab with the accent and gives every control a focus outline")
- 수정 파일: frontend/src/components/submit-panel.tsx, frontend/src/app/page.tsx (제목 크기는 모양만이라 테스트 없이 AC-16)
- 커밋: feat(ui): restyle the submit panel with the shared classes
- [x] RED (선택 탭·컨트롤 클래스 불일치 (tablist 부모 단언은 구현 뒤 수정))  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 작업 목록의 행·링크·진행 바·빈 상태가 새 모양이고 상태 점이 있다
- AC: AC-7, AC-10
- 테스트: unit — frontend/src/components/job-list.test.tsx ("draws the list as a card with a focus outline on rows, an accent progress bar and a status dot")
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): restyle the job list as a bordered card
- [x] RED (카드·포커스·진행 바·상태 점 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 결과 화면의 진행 카드 진행 바가 secondary이고 플랫폼 배지가 알약이다
- AC: AC-10
- 테스트: unit — frontend/src/components/job-progress.test.tsx (새 파일, "fills the progress bar with the accent text color token") + frontend/src/components/platform-badge.test.tsx ("draws the badge as a bordered pill")
- 수정 파일: frontend/src/components/job-progress.tsx, frontend/src/components/platform-badge.tsx
- 커밋: feat(ui): restyle the progress card and the platform badge
- [x] RED (진행 바 bg-primary·배지 rounded-md 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 로그인 화면이 새 패널·버튼 모양과 포커스 외곽선을 가진다
- AC: AC-7
- 테스트: unit — frontend/src/app/login/page.test.tsx ("restyles the panels and gives the Google link the outline button classes")
- 수정 파일: frontend/src/app/login/page.tsx
- 커밋: feat(ui): restyle the login page
- [x] RED (패널·Google 버튼 클래스 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 결과 헤더의 복사 버튼이 작은 테두리 버튼이다
- AC: AC-7
- 테스트: unit — frontend/src/components/result-header.test.tsx ("styles the copy button as a small outline button")
- 수정 파일: frontend/src/components/result-header.tsx
- 커밋: feat(ui): restyle the result header
- [x] RED (복사 버튼·카드 클래스 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 작업 화면의 안내·실패 카드 링크가 공유 링크 클래스를 쓴다
- AC: AC-7
- 테스트: unit — frontend/src/components/job-view.test.tsx ("styles the problem and failure links with the shared link classes")
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): restyle the notices of the result screen
- [x] RED (링크 text-primary underline 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T14 결과 영역 카드와 내보내기 버튼이 새 모양이다
- AC: AC-7
- 테스트: unit — frontend/src/components/export-buttons.test.tsx ("styles the download buttons as small outline buttons") + frontend/src/components/result-area.test.tsx ("draws the result area as a card")
- 수정 파일: frontend/src/components/export-buttons.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): restyle the result area and the export buttons
- [x] RED (내보내기 버튼·결과 카드 클래스 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T15 댓글 미리보기의 복사 버튼이 주 버튼이다
- AC: AC-7
- 테스트: unit — frontend/src/components/comment-preview.test.tsx ("styles the copy button as the primary button and the preview as a bordered block")
- 수정 파일: frontend/src/components/comment-preview.tsx
- 커밋: feat(ui): restyle the comment preview
- [x] RED (복사 버튼·미리보기 클래스 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T16 트랙 추가 폼의 입력칸·버튼이 공유 클래스를 쓴다
- AC: AC-7
- 테스트: unit — frontend/src/components/track-form.test.tsx ("gives the add form inputs and buttons the shared classes and a focus outline")
- 수정 파일: frontend/src/components/track-form.tsx
- 커밋: feat(ui): restyle the track add form
- [x] RED (추가 폼 클래스 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T17 트랙 행의 시각·재생 중·곡명 입력 필요·수정/삭제 버튼이 새 모양이다
- AC: AC-7
- 테스트: unit — frontend/src/components/track-list.test.tsx ("colors the timestamp and the playing row with the accent and styles the row buttons")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): restyle the track rows
- [x] RED (행 클래스 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T18 트랙 편집 폼과 곡 추천 펼침이 공유 클래스를 쓴다
- AC: AC-7
- 테스트: unit — frontend/src/components/track-list.test.tsx ("gives the edit form and the suggestion picker the shared classes and a focus outline")
- 수정 파일: frontend/src/components/track-list.tsx (T17과 같은 파일, 다른 동작)
- 커밋: feat(ui): restyle the track edit form and the suggestions
- [x] RED (편집 폼·추천 선택 클래스 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T19 컴포넌트에 주 버튼 클래스 복사본과 색 리터럴이 없다는 것을 가드한다
- AC: AC-6, AC-11
- 테스트: unit — frontend/src/app/ui-classes.test.ts ("keeps the primary button classes in ui.ts only") + 기존 frontend/src/app/no-color-literals.test.ts
  - 유형: 확인 테스트 — T5~T18 뒤에는 처음부터 통과한다. 가드가 잡는지 컴포넌트에 임시로 `bg-primary … text-on-primary` 클래스를 넣어(그리고 `text-[#fff]`를 넣어) 실패를 확인하고 되돌린다.
- 수정 파일: 없음 (테스트만)
- 커밋: test(ui): keep button classes in the shared constants
- [x] RED (확인 테스트; export-buttons에 bg-primary text-on-primary와 text-[#fff]를 임시로 넣어 두 가드 실패를 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T20 본문 글꼴이 Pretendard이고 Plus Jakarta Sans가 빠진다
- AC: AC-8
- 테스트: unit — frontend/src/app/fonts.test.ts ("exports the Pretendard and JetBrains Mono variable classes together, points --font-sans at Pretendard and ships the OFL license"), layout.test.tsx 목 갱신
- 수정 파일: frontend/src/app/fonts.ts, frontend/src/app/globals.css (+ frontend/src/app/fonts/PretendardVariable.woff2, frontend/src/app/fonts/LICENSE-Pretendard.txt 새 파일)
- 커밋: feat(ui): set the body font to Pretendard
- [x] RED (fonts.ts가 Plus Jakarta Sans를 불러와 목 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T21 브라우저가 라이트·다크에서 서비스 팔레트와 Pretendard를 그린다
- AC: AC-13
- 테스트: e2e — frontend/e2e/theme.spec.ts ("paints the service palette and Pretendard in light"/"…in dark", 기대값 변경)
  - 유형: 확인 테스트 — T1·T20 뒤에는 통과한다. 기대값 하나를 틀리게 바꿔 실패를 확인하고 되돌린다. 로그인 화면이 켜진 뒤(`document.fonts.ready`)의 `body` `font-family`를 본다.
- 수정 파일: 없음 (테스트만)
- 커밋: test(e2e): check the service theme colors and font in a real browser
- [x] RED (확인 테스트; 라이트 배경 기대값을 옛 값으로 바꿔 실패를 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T22 설계 문서가 서비스 테마를 설명한다
- AC: AC-15
- 테스트: 없음 (문서; spec-verify가 확인)
- 수정 파일: DESIGN.md (11장 "디자인 시스템"; PRD FR-17과 tokens-*.md 머리말은 이미 갱신됨 — 확인만)
- 커밋: docs(design): describe the service theme in the design system
- [ ] RED N/A (문서 태스크)  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
