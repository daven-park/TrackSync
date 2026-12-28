# 122 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 프런트만 바뀐다(백엔드·API·데이터 변경 없음). VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`
  (커버리지 100% 유지. Node 22 필요: `node --version`이 22가 아니면 Node 22를 PATH 앞에 둔다). 전체 e2e는 T11 뒤와 spec-verify에서 돈다.
- 이름·값·문구·클래스는 [contract.md](contract.md)를 그대로 쓴다. 새 의존성 없음(`next-themes` 같은 라이브러리를 쓰지 않는다).
- **jsdom에는 `window.matchMedia`가 없다.** `systemTheme()`은 `typeof window.matchMedia !== "function"`이면 `"light"`를 돌려준다(그래서 상단바를 렌더하는
  기존 테스트가 깨지지 않는다). OS 값을 바꿔야 하는 테스트는 `vi.stubGlobal("matchMedia", …)`로 `{ matches, addEventListener, removeEventListener }`를 돌려주는
  가짜를 넣고, `change` 리스너를 붙잡아 직접 호출한다.
- 테스트마다 `localStorage.clear()`와 `document.documentElement.removeAttribute("data-theme")`로 되돌린다(`afterEach`). localStorage 예외는
  `vi.spyOn(Storage.prototype, "getItem" | "setItem").mockImplementation(() => { throw new Error("blocked"); })`.
- `useTheme()`의 서버 스냅샷(`null`)은 `react-dom/server`의 `renderToString`으로 렌더해서 확인한다(클라이언트 `render`는 `getSnapshot`을 쓴다).
- 상호작용 컴포넌트의 버튼 찾기는 계약의 `aria-label`·이름 그대로(`getByRole("button", { name: "다크 모드로 전환" })`, `getByRole("radio", { name: "다크" })`).
  클래스 비교는 `toHaveClass(...CONST.split(" "))`.

## 기존 테스트 변경
- T1: `globals.test.ts`의 "defines the same --color-* names in the light and dark blocks"는 그대로 통과해야 한다(`darkTokens()`가 미디어 쿼리 안 첫 블록을 읽는다).
  `test-utils/color-tokens.ts`의 `blockAfter(globalsCss, "@media (prefers-color-scheme: dark)", ":root")`는 `:root:not(…)`의 `{`를 찾으므로 바꾸지 않는다.
- T7: `topbar.test.tsx`는 `vi.mock("./theme-toggle", () => ({ ThemeToggle: () => <button type="button">테마</button> }))`를 더한다(다른 기대값은 그대로).
  새 `it`에서 그 가짜 버튼의 위치를 본다.
- T9: `app/settings/page.test.tsx`는 `vi.mock("@/components/theme-settings", …)`을 더하고 순서를 본다.
- 그 밖의 기존 테스트(e2e 셀렉터, `theme.spec.ts`의 OS 테마 확인)는 바꾸지 않고 통과해야 한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T4, T10 |
| AC-4 | T3 |
| AC-5 | T5, T6 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T8 |
| AC-9 | T5, T8 |
| AC-10 | T8, T9 |
| AC-11 | T11 |
| AC-12 | T11 (뒤에 전체 Playwright), spec-verify |
| AC-13 | T12 |
| AC-14 | (스크린샷 — spec-verify) |

## 태스크

### T1 다크 값이 OS 다크(라이트 고정 제외)와 다크 고정 두 곳에서 같은 값으로 적용된다
- 담당: Codex
- AC: AC-1
- 테스트: unit — frontend/src/app/globals.test.ts 새 `it("applies the dark values under the OS query and under data-theme=dark, with color-scheme")`
- 수정 파일: frontend/src/app/globals.css, frontend/src/test-utils/color-tokens.ts
- 메모: contract.md "globals.css"의 모양 그대로. `@media (prefers-color-scheme: dark) { :root { … } }`의 선택자를 `:root:not([data-theme="light"])`로 바꾸고
  `color-scheme: dark;`를 넣는다. 그 아래(미디어 쿼리 밖)에 `:root[data-theme="dark"] { color-scheme: dark; …같은 25개… }`를 새로 둔다.
  `@theme static` 블록 다음, 미디어 쿼리 앞에 `:root { color-scheme: light; }`. 파일 맨 위 주석에 "data-theme이 있으면 OS보다 우선(specs/122)" 한 줄을 더한다.
  `color-tokens.ts`에 `export const forcedDarkTokens = () => tokenValues(blockAfter(globalsCss, ':root[data-theme="dark"]'));`를 더한다.
  테스트: `blockAfter(globalsCss, "@media (prefers-color-scheme: dark)", ':root:not([data-theme="light"])')`가 있고(없으면 `blockAfter`가 던짐),
  `Object.fromEntries(forcedDarkTokens())`가 `Object.fromEntries(darkTokens())`와 같고 25개이며, 두 다크 블록 본문에 `color-scheme: dark`,
  라이트는 정규식 `/:root\s*\{\s*color-scheme:\s*light;?\s*\}/`가 `globalsCss`에 맞는지 본다. 기존 `SERVICE.dark` 값 표와도 같다.
- 커밋: feat(ui): let data-theme override the OS color scheme
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 테마 저장값을 안전하게 읽고 쓴다
- 담당: Codex
- AC: AC-2
- 테스트: unit — frontend/src/lib/theme.test.ts `it("reads only light or dark from storage and treats failures as no choice")`, `it("applies the chosen theme even when storage refuses the write")`
- 수정 파일: frontend/src/lib/theme.ts (새 파일)
- 메모: contract.md "내부 인터페이스"의 `Theme`, `THEMES`, `THEME_STORAGE_KEY`, `isTheme`, `readStoredTheme`, `chooseTheme`만 이 태스크에서 만든다.
  `chooseTheme`: `document.documentElement.dataset.theme = theme` → `try { localStorage.setItem(KEY, theme) } catch {}` → 같은 탭 알림(이 태스크에서는 모듈 안
  `const listeners = new Set<() => void>()`를 만들고 하나씩 호출; 구독 함수는 T5). 기대값: `dark`/`light`/`blue`/없음/getItem 예외 → `"dark"`/`"light"`/`null`/`null`/`null`.
  setItem 예외에서 `chooseTheme("dark")`가 던지지 않고 `document.documentElement.dataset.theme === "dark"`. `as` 캐스트 대신 `isTheme` 타입 가드를 쓴다.
- 커밋: feat(ui): read and store the chosen theme
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 지금 테마는 저장값, 없으면 OS 값이다
- 담당: Codex
- AC: AC-4
- 테스트: unit — frontend/src/lib/theme.test.ts `it("follows the OS until a theme is stored")`
- 수정 파일: frontend/src/lib/theme.ts
- 메모: `systemTheme()`(matchMedia 없음 → `"light"`, 공통 참고), `currentTheme()`. 경우: 저장 없음 + OS 라이트 → `light`, 저장 없음 + OS 다크 → `dark`,
  저장 `light` + OS 다크 → `light`, matchMedia 없음 → `light`.
- 커밋: feat(ui): resolve the current theme from storage or the OS
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 첫 그림 전 스크립트가 저장된 테마만 html에 넣는다
- 담당: Codex
- AC: AC-3
- 테스트: unit — frontend/src/lib/theme.test.ts `it("sets data-theme before React only for a stored light or dark")`
- 수정 파일: frontend/src/lib/theme.ts
- 메모: `THEME_INIT_SCRIPT`는 contract.md의 한 줄과 같은 동작. 키는 `JSON.stringify(THEME_STORAGE_KEY)`로 넣는다. 테스트는 `new Function(THEME_INIT_SCRIPT)()`로
  실행한다: 저장 `dark`·`light` → `data-theme`이 그 값, 없음·`"blue"`·getItem 예외 → `hasAttribute("data-theme") === false`이고 던지지 않음.
  `THEME_INIT_SCRIPT`에 `=>`·`let`·`const`가 없는지도 본다(ES5).
- 커밋: feat(ui): add the pre-paint theme script
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 테마 구독이 OS 변경·다른 탭·같은 탭 선택을 알린다
- 담당: Codex
- AC: AC-5, AC-9
- 테스트: unit — frontend/src/lib/theme.test.ts `it("notifies on OS changes, same-tab choices and other-tab storage events until unsubscribed")`, `it("useTheme returns null on the server and the current theme on the client")`
- 수정 파일: frontend/src/lib/theme.ts
- 메모: `subscribeTheme(onChange)`: T2의 `listeners`에 넣고, `matchMedia("(prefers-color-scheme: dark)")`가 있으면 `change` 리스너, `window`에 `storage` 리스너.
  `storage`는 `event.key === THEME_STORAGE_KEY`일 때만: 새 값이 `isTheme`이면 `document.documentElement.dataset.theme = 그 값` 후 `onChange()`. 다른 키는 무시.
  해제 함수는 셋 다 뗀다(해제 뒤 `chooseTheme`·`change`·`storage`에 호출 없음을 본다). `useTheme()`: `useSyncExternalStore(subscribeTheme, currentTheme, () => null)`.
  서버 스냅샷은 `renderToString(<Probe />)`(Probe가 `String(useTheme())`를 그림)이 `"null"`, 클라이언트 `render`는 `"light"`.
  matchMedia 없는 환경에서도 구독이 던지지 않는다. React import는 이 파일에서 `useSyncExternalStore`만.
- 커밋: feat(ui): subscribe to theme changes
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 상단바 테마 토글이 반대 테마로 바꾸고 할 일을 이름으로 말한다
- 담당: Codex
- AC: AC-5, AC-6
- 테스트: unit — frontend/src/components/theme-toggle.test.tsx `it("switches to the opposite theme and names the next action")`, `it("follows the OS only until a theme is chosen")`
- 수정 파일: frontend/src/components/theme-toggle.tsx (새 파일)
- 메모: contract.md "ThemeToggle" 표 그대로. `"use client"`. 아이콘 `Moon`·`Sun`(lucide-react, `className={ICON}`, `aria-hidden="true"`),
  `className={`${BUTTON_OUTLINE_SM} px-2`}`, `aria-label`과 `title`이 같은 글자. 첫 테스트: OS 라이트·저장 없음 → "다크 모드로 전환"(svg에 `lucide-moon`) → 클릭 →
  `data-theme` `dark`, `localStorage.getItem("tracksync-theme") === "dark"`, 이름 "라이트 모드로 전환"(`lucide-sun`) → 클릭 → `light`. 클래스에 `focus-visible:outline-secondary`.
  둘째 테스트: 저장 없음, 가짜 matchMedia `change`를 `matches: true`로 부르면(`act`) 이름이 "라이트 모드로 전환"; 저장 `light`로 렌더 후 같은 `change` → "다크 모드로 전환" 그대로.
  하이드레이션 전(`renderToString`) 이름 "테마 전환"과 그 상태에서의 클릭 동작(`currentTheme()`의 반대)은 같은 파일 첫 `it` 안에서 확인해 분기 100%를 맞춘다
  (클릭 확인은 `null`을 강제할 수 없으면 핸들러를 `currentTheme()` 기준으로 짜서 분기를 없앤다: `onClick={() => chooseTheme(currentTheme() === "dark" ? "light" : "dark")}`).
- 커밋: feat(ui): add the theme toggle button
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 상단바가 로그인 여부와 상관없이 테마 토글을 맨 앞에 둔다
- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/components/topbar.test.tsx 새 `it("puts the theme toggle first in the actions for every sign-in state")`
- 수정 파일: frontend/src/components/topbar.tsx
- 메모: contract.md "상단바". 오른쪽 `div.flex.items-center.gap-2.md:gap-3`의 첫 자식으로 `<ThemeToggle />`(조건 밖). 테스트는 공통의 가짜 `ThemeToggle`(`<button>테마</button>`)로:
  로그인(ME_RESPONSE) → `PRO 업그레이드` 링크의 `previousElementSibling`이 "테마" 버튼; 비로그인(401) → "로그인" 링크의 `previousElementSibling`이 "테마";
  확인 중(fetch가 안 끝나는 Promise) → "테마" 버튼이 있음. 기존 `upgrade.parentElement` 클래스 기대는 그대로 통과한다.
- 커밋: feat(ui): show the theme toggle in the top bar
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 설정 카드에서 라이트·다크를 고르고 지금 테마를 표시한다
- 담당: Codex
- AC: AC-8, AC-9, AC-10
- 테스트: unit — frontend/src/components/theme-settings.test.tsx `it("shows the current theme and stores the chosen one")`, `it("stays in sync with the top bar toggle and other tabs")`
- 수정 파일: frontend/src/components/theme-settings.tsx (새 파일)
- 메모: contract.md "설정 카드" 클래스·문구 그대로(`Palette` 아이콘 `size-5 shrink-0 text-secondary`, 제목 `h2` "화면 테마" `flex items-center gap-2 text-lg font-semibold`,
  설명 `text-sm text-on-surface-variant`, 선택지 아이콘 `Sun`·`Moon` `ICON`). `useTheme()` 사용. 첫 테스트: `region "화면 테마"`, `radiogroup "화면 테마"`, "라이트" checked →
  "다크" 클릭 → `data-theme` `dark`, 저장 `dark`, "다크" checked·"라이트" unchecked, 선택지에 `focus-visible:outline-secondary`·`aria-checked:bg-primary-container`.
  하이드레이션 전(`renderToString`)엔 둘 다 `aria-checked="false"`. 로그인과 무관함(AC-10): 첫 테스트에서 `vi.stubGlobal("fetch", vi.fn())`을 넣고
  렌더·클릭 뒤 `fetch`가 한 번도 불리지 않았고 두 선택지가 `disabled`가 아님을 본다. 둘째 테스트: `<><ThemeToggle /><ThemeSettings /></>`를 렌더해 토글 클릭 → "다크" checked;
  `localStorage.setItem` 후 `window.dispatchEvent(new StorageEvent("storage", { key: "tracksync-theme", newValue: "light" }))`(`act`) → "라이트" checked, 토글 이름 "다크 모드로 전환".
- 커밋: feat(ui): add the theme settings card
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 설정 화면이 화면 테마 카드를 YouTube 채널 카드 앞에 둔다
- 담당: Codex
- AC: AC-10
- 테스트: unit — frontend/src/app/settings/page.test.tsx 새 `it("puts the theme card before the YouTube channel card")`
- 수정 파일: frontend/src/app/settings/page.tsx
- 메모: `<h1>` 다음 `<ThemeSettings />`, 그다음 `<SettingsForm />`. 테스트는 `vi.mock("@/components/theme-settings", () => ({ ThemeSettings: () => <section aria-label="화면 테마">테마 카드</section> }))`
  로 두 region의 문서 순서(`compareDocumentPosition` & `DOCUMENT_POSITION_FOLLOWING`)를 본다. 로그인과 무관함은 T8이 본다.
- 커밋: feat(ui): add the theme card to the settings page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T10 루트 레이아웃이 head에 첫 그림 전 스크립트를 넣는다
- 담당: Codex
- AC: AC-3
- 테스트: unit — frontend/src/app/layout.test.tsx 새 `it("runs the theme script in head and tolerates the attribute it adds")`
- 수정 파일: frontend/src/app/layout.tsx, frontend/src/lib/theme-init.ts, frontend/src/lib/theme.ts
- Next.js 서버 레이아웃은 React 훅을 가져올 수 없으므로 저장 키와 초기 스크립트를 theme-init.ts에서 직접 가져온다. theme.ts도 두 상수를 다시 내보낸다.
- 메모: contract.md "루트 레이아웃". `<html … suppressHydrationWarning>` + `<head><script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} /></head>`.
  테스트는 `renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>{null}</RootLayout>)`(타입이 맞지 않으면 `RootLayout`이 받는 props 형태에 맞춘다; `as`·`any` 금지)로
  HTML 문자열에서 `<head><script>` 안에 `THEME_INIT_SCRIPT`가 그대로 있고 `<head>`가 `<body` 앞에 있는지 본다. `@/components/app-shell`은
  `vi.mock`으로 `({ children }) => <>{children}</>`. 기존 `next/font` 목은 그대로. 파일의 `v8 ignore` 주석은 그대로 둔다.
- 커밋: feat(ui): apply the stored theme before the first paint
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T11 실제 브라우저에서 고른 테마가 새로 고침과 셸 없는 화면까지 유지된다
- 담당: Codex
- AC: AC-11, AC-12
- 테스트: e2e — frontend/e2e/theme-toggle.spec.ts `test("keeps the chosen dark theme over a light OS across reload and pages")`, `test("keeps a stored light theme over a dark OS")`
  - 유형: 확인 테스트 — T10 뒤에는 처음부터 통과한다. 가드 확인: `layout.tsx`의 `<script>`를 임시로 빼고 첫 테스트의 "새로 고침 직후 data-theme" 기대가 실패하는지 본 뒤 되돌린다.
- 수정 파일: 없음 (테스트만)
- 메모: 로그인 세션은 기존 e2e 설정(storageState) 그대로. 첫 테스트: `emulateMedia({ colorScheme: "light" })` → `/` → `getByRole("button", { name: "다크 모드로 전환" })` 클릭 →
  `body` 배경 `rgb(0, 0, 0)` → `page.reload({ waitUntil: "domcontentloaded" })` 직후 `page.locator("html")`의 `data-theme` `dark`와 배경 검정 → `/login` 배경 검정 →
  `/settings`에서 `getByRole("radio", { name: "라이트" })` 클릭 → 배경 `rgb(255, 255, 255)`. 둘째: `emulateMedia({ colorScheme: "dark" })`, `page.addInitScript`로
  `localStorage.setItem("tracksync-theme", "light")` → `/` 배경 흰색. 둘 다 콘솔 오류 없음(`theme.spec.ts`처럼 401 제외). 끝나고 전체 Playwright(`pnpm --dir frontend test:e2e`)를 한 번 돌려 AC-12를 본다.
- 커밋: test(e2e): check the chosen theme across reloads and pages
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T12 문서가 구현된 테마 전환과 맞는지 대조한다
- 담당: Codex
- AC: AC-13
- 테스트: 문서 — DESIGN.md 11장 "테마", docs/prd.md FR-17, docs/wireframe-analysis.md W-11 (spec-define 커밋에서 갱신; 구현과 다른 점이 있으면 고친다)
- 수정 파일: DESIGN.md, docs/prd.md, docs/wireframe-analysis.md
- 메모: 키 이름 `tracksync-theme`, 토글 위치(상단바 맨 앞), 설정 카드 이름 "화면 테마"가 문서와 구현에서 같은지 본다. 다르면 `docs(design): …` 커밋, 같으면 커밋 없음.
- 커밋: docs(design): align the theme toggle description (필요할 때만)
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
