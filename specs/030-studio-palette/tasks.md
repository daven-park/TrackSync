# 030 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 프런트만 바뀐다(문서 제외). VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22: `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`). e2e는 T7과 spec-verify.
- 색 값은 [contract.md](contract.md)의 표를 그대로 쓴다. 표와 다르게 하고 싶으면 계약을 먼저 고친다.
- 새 테스트는 `frontend/src/app/globals.test.ts`(CSS 파싱 헬퍼가 이미 있다)와 같은 방식으로 `globals.css`·SVG·문서 파일을 읽는다(`// @vitest-environment node`).

## 기존 테스트 변경
- 없음. `logo.test.tsx`(대비 3:1)와 `globals.test.ts`(이름 집합)는 값이 아니라 규칙을 보므로 새 값에서도 통과해야 한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T3 |
| AC-3 | T2 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T8 |
| AC-9 | (스크린샷 — spec-verify) |

## 태스크

### T1 globals.css가 스튜디오 팔레트 값을 쓴다
- AC: AC-1
- 테스트: unit — frontend/src/app/globals.test.ts ("uses the studio palette values in the light and dark blocks")
- 수정 파일: frontend/src/app/globals.css
- 커밋: feat(ui): switch the color tokens to the studio palette
- 메모: 기대값은 contract.md 표를 테스트 안 객체로 옮겨 적는다(라이트·다크 각 22개 고유 값; `surface`는 `background`와 같고 `on-background`는 `on-surface`와 같다).
- [x] RED (팔레트 값 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 보라·인디고 색상각의 토큰이 없다는 것을 가드한다
- AC: AC-3
- 테스트: unit — frontend/src/app/globals.test.ts ("has no purple or indigo token")
  - 유형: 확인 테스트 — T1 뒤에는 처음부터 통과. RED는 옛 값으로 돌려(`git stash` 금지: 값 하나를 임시로 `#7c3aed`로 바꿔) 실패하는 것을 보고 되돌린다.
- 수정 파일: 없음 (테스트만)
- 커밋: test(ui): keep purple and indigo out of the color tokens
- [x] RED N/A (확인 테스트; secondary를 임시로 #7c3aed로 바꿔 가드 실패를 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 텍스트 토큰이 표면 위에서 AA 대비를 지킨다
- AC: AC-2
- 테스트: unit — frontend/src/app/globals.test.ts ("keeps text tokens at 4.5:1 on their surfaces and outlines at 3:1")
  - 유형: 확인 테스트 — 계약의 값은 이 기준을 만족하도록 골랐다. 대비 함수가 실제로 잡는지 값 하나를 임시로 낮춰 실패를 확인하고 되돌린다.
- 수정 파일: 없음 (테스트만; `logo.test.tsx`의 대비 헬퍼를 중복하지 않도록 `src/lib/contrast.ts`로 뽑는다면 그 파일 포함 — 쓰는 곳이 둘이면 뽑는다)
- 커밋: test(ui): check color token contrast in both themes
- [x] RED N/A (확인 테스트; light primary를 임시로 #c26a1a로 낮춰 대비 실패를 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 로고가 그라데이션 없이 앰버와 초록만 쓴다
- AC: AC-4
- 테스트: unit — frontend/src/app/logo-asset.test.ts ("uses only the studio colors without gradients and matches the design copy")
- 수정 파일: frontend/public/logo.svg, docs/design/logo.svg
- 커밋: feat(ui): redraw the logo in the studio palette
- [x] RED (그라데이션 존재)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 컴포넌트에 색 리터럴이 없다는 것을 가드한다
- AC: AC-5
- 테스트: unit — frontend/src/app/no-color-literals.test.ts ("has no hex, rgb or hsl color literals in components and pages")
  - 유형: 확인 테스트 — 지금도 통과한다. 가드가 잡는지 임시로 `text-[#fff]`를 넣어 실패를 확인하고 되돌린다.
- 수정 파일: 없음 (테스트만)
- 커밋: test(ui): forbid color literals outside the tokens
- [x] RED N/A (확인 테스트; logo.tsx에 임시 text-[#fff]를 넣어 가드 실패를 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 디자인 토큰 문서가 새 팔레트와 같다
- AC: AC-6
- 테스트: unit — frontend/src/app/design-tokens-doc.test.ts ("lists the globals.css values in tokens-light.md and tokens-dark.md")
- 수정 파일: docs/design/tokens-light.md, docs/design/tokens-dark.md
- 커밋: docs(design): replace the token files with the studio palette
- [x] RED (옛 문서 값 불일치)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 브라우저가 라이트·다크에서 팔레트를 그린다
- AC: AC-7
- 테스트: e2e — frontend/e2e/theme.spec.ts ("paints the studio palette in light and dark")
  - 유형: 확인 테스트 — T1 뒤에는 통과한다. RED는 T1 직전 커밋에서 이 파일만 가져와 돌려(`git show 가.. :css`는 쓰지 않고) 옛 값에서 실패하는 것으로 갈음한다 — 어렵다면 `N/A (T1에서 구현)`.
- 수정 파일: 없음 (테스트만)
- 커밋: test(e2e): check the theme colors in a real browser
- [x] RED (옛 globals.css로 돌리면 배경색 불일치 — 확인 후 복원)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 설계 문서와 PRD가 새 컨셉을 설명한다
- AC: AC-8
- 테스트: 없음 (문서; spec-verify가 확인)
- 수정 파일: DESIGN.md (11장 "디자인 시스템"), docs/prd.md (FR-17은 spec-define에서 이미 갱신 — 확인만)
- 커밋: docs(design): describe the studio palette in the design system
- [x] RED N/A (문서 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
