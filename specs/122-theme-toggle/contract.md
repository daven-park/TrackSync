# 122 계약 — 라이트·다크 수동 전환

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). API·도메인·데이터는 바뀌지 않는다.
색 값은 [075 계약](../075-service-theme/contract.md#디자인-토큰-값) 그대로다. 디자인 기준 사본: Claude 아티팩트 "TrackSync" 디자인 시스템(ThemeToggle).

## 테마 결정 규칙

| `<html data-theme>` | 저장값(`localStorage["tracksync-theme"]`) | 그려지는 테마 |
|---|---|---|
| 없음 | 없음·잘못된 값·읽기 실패 | OS(`prefers-color-scheme`) |
| `light` | `light` | 라이트(OS 무시) |
| `dark` | `dark` | 다크(OS 무시) |

`data-theme`과 저장값은 항상 같이 움직인다. `data-theme`을 지우는 동작은 없다(2단 토글).

## globals.css

```css
@theme static { /* 075 라이트 값 25개, 그대로 */ }

:root { color-scheme: light; }

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { color-scheme: dark; /* 075 다크 값 25개 */ }
}

:root[data-theme="dark"] { color-scheme: dark; /* 같은 다크 값 25개 */ }
```

- 두 다크 블록의 `--color-*` 이름·값은 같다(테스트가 비교). `test-utils/color-tokens.ts`의 `darkTokens()`는 첫 블록(미디어 쿼리 안)을 읽는다.
- `@theme inline`(글꼴)과 `body` 규칙은 그대로.

## 내부 인터페이스 — `frontend/src/lib/theme.ts`

```ts
export type Theme = "light" | "dark";
export const THEMES: readonly Theme[];                 // ["light", "dark"]
export const THEME_STORAGE_KEY = "tracksync-theme";
export function isTheme(value: unknown): value is Theme;
export function readStoredTheme(): Theme | null;       // localStorage 없음·예외·잘못된 값 → null
export function systemTheme(): Theme;                  // matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"
export function currentTheme(): Theme;                 // readStoredTheme() ?? systemTheme()
export function chooseTheme(theme: Theme): void;       // <html data-theme> = theme, localStorage 쓰기(예외 무시), 같은 탭 구독자에게 알림
export function subscribeTheme(onChange: () => void): () => void; // OS 변경(matchMedia change)·다른 탭(storage, 이 키만)·같은 탭 chooseTheme을 구독, 해제 함수 반환
export function useTheme(): Theme | null;              // useSyncExternalStore(subscribeTheme, currentTheme, () => null); 서버·하이드레이션 전 null
export const THEME_INIT_SCRIPT: string;                // <head> 인라인 스크립트 본문(아래)
```

- 다른 탭의 `storage` 이벤트로 값이 오면 이 탭의 `<html data-theme>`도 그 값으로 맞춘다.
- 같은 탭 알림은 모듈 안의 구독자 목록(또는 `window`의 사용자 이벤트 `tracksync-theme`)으로 한다. 추상화(클래스·Protocol)는 만들지 않는다.

`THEME_INIT_SCRIPT` (의존 없는 ES5 한 줄, 키 문자열은 상수에서 만든다):

```js
try{var t=localStorage.getItem("tracksync-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}
```

저장 키와 초기 스크립트의 정의는 서버와 클라이언트가 공유하는 `frontend/src/lib/theme-init.ts`에 둔다. `theme.ts`는 둘을 다시 내보내고 서버 레이아웃은 훅 의존성이 없는 `theme-init.ts`에서 직접 가져온다.

## 루트 레이아웃 — `frontend/src/app/layout.tsx`

```tsx
<html lang="ko" className={`${fontVariables} h-full antialiased`} suppressHydrationWarning>
  <head>
    <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
  </head>
  <body …>
```

## 화면

### `frontend/src/components/theme-toggle.tsx` — `ThemeToggle()`

| 지금 테마 (`useTheme()`) | 아이콘 (lucide, `ICON`, `aria-hidden`) | `aria-label` | 누르면 |
|---|---|---|---|
| `null` (하이드레이션 전) | 달 | "테마 전환" | `chooseTheme(반대 of currentTheme())` |
| `light` | `Moon` | "다크 모드로 전환" | `chooseTheme("dark")` |
| `dark` | `Sun` | "라이트 모드로 전환" | `chooseTheme("light")` |

- `<button type="button" className={`${BUTTON_OUTLINE_SM} px-2`}>`. 글자 없음(아이콘 버튼).
- `title`도 `aria-label`과 같은 글자.

### 상단바 — `frontend/src/components/topbar.tsx`

- 오른쪽 묶음의 **맨 앞**에 `ThemeToggle`. 로그인한 상태: `ThemeToggle` → PRO 업그레이드 → 알림 → 설정 → 아바타 → 로그아웃.
  비로그인: `ThemeToggle` → 로그인. 확인 중(`me === undefined`): `ThemeToggle`만.
- 375px 1행(로고 | 계정 동작)에 그대로 들어간다(가로 스크롤 없음).

### 설정 카드 — `frontend/src/components/theme-settings.tsx` — `ThemeSettings()`

```
┌ CARD p-4 md:p-6 ─────────────────────────────┐
│ [Palette 20px secondary] 화면 테마  (h2 text-lg semibold) │
│ 처음에는 기기 설정을 따라요. 고르면 이 브라우저에 기억해요.  (text-sm on-surface-variant) │
│ ┌ radiogroup "화면 테마" (Tabs 트랙 모양) ─────┐ │
│ │ [Sun] 라이트  │ [Moon] 다크               │ │
│ └───────────────────────────────────────┘ │
└──────────────────────────────────────────────┘
```

- `section aria-label="화면 테마"` + `CARD flex flex-col gap-4 p-4 md:p-6`.
- `div role="radiogroup" aria-label="화면 테마" className="flex gap-1 rounded-lg bg-surface-container p-1"`.
- 선택지: `button role="radio" aria-checked={theme === value}`, 클래스는 제출 패널 탭과 같은 모양에서 `aria-selected:` 대신 `aria-checked:` —
  `inline-flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-on-surface-variant hover:text-on-surface aria-checked:bg-primary-container aria-checked:font-semibold aria-checked:text-on-primary-container ${FOCUS}`.
- `theme === null`(하이드레이션 전)이면 둘 다 `aria-checked="false"`.
- 누르면 `chooseTheme(value)`. 로그인 여부와 무관.

### 설정 화면 — `frontend/src/app/settings/page.tsx`

`<h1>설정</h1>` 다음 `ThemeSettings`, 그다음 기존 `SettingsForm`.

## 문구

| 자리 | 문구 |
|---|---|
| 토글(라이트일 때) | 다크 모드로 전환 |
| 토글(다크일 때) | 라이트 모드로 전환 |
| 토글(하이드레이션 전) | 테마 전환 |
| 설정 카드 제목·그룹 이름 | 화면 테마 |
| 설정 카드 설명 | 처음에는 기기 설정을 따라요. 고르면 이 브라우저에 기억해요. |
| 선택지 | 라이트 · 다크 |
