# 006 계약

## 사용하는 API
| 호출 | 용도 |
|---|---|
| `GET /auth/me` (credentials include) | 200 `{id, email}` → 로그인 상태 / 401 → 비로그인 |
| `POST /auth/logout` (credentials include) | 200 → 쿠키 삭제 |

## 디자인 토큰 (`frontend/src/app/globals.css`)

필수 토큰 — 라이트는 `@theme static { … }`, 다크는 `@media (prefers-color-scheme: dark) { :root { … } }`에 같은 이름으로
정의한다 (`static`이라야 쓰이지 않는 토큰도 CSS 변수로 나온다).
값은 [tokens-light.md](../../docs/design/tokens-light.md) / [tokens-dark.md](../../docs/design/tokens-dark.md)의 같은 이름.

```
--color-background  --color-on-background
--color-surface  --color-surface-container-lowest  --color-surface-container-low
--color-surface-container  --color-surface-container-high  --color-surface-container-highest
--color-on-surface  --color-on-surface-variant
--color-outline  --color-outline-variant
--color-primary  --color-on-primary  --color-primary-container  --color-on-primary-container
--color-secondary  --color-on-secondary
--color-tertiary  --color-on-tertiary
--color-error  --color-on-error  --color-error-container  --color-on-error-container
```
- `@theme` 변수 이름이 곧 Tailwind 색 이름이다(`--color-surface` → `bg-surface`, `text-on-surface` …). 유틸리티는 `var(--color-…)`를
  쓰므로 다크 블록이 값만 바꾼다. 같은 이름을 `:root`에 따로 정의하고 `@theme inline`으로 되돌려 연결하면 순환 참조가 되므로 쓰지 않는다.
- 폰트(`@theme inline`): `--font-sans` = Plus Jakarta Sans 변수 + `"Apple SD Gothic Neo", "Noto Sans KR", sans-serif`,
  `--font-mono` = JetBrains Mono 변수 + `ui-monospace, monospace`. 숫자는 `tabular-nums`.
- 컴포넌트에 hex 색을 직접 쓰지 않는다 (CONTRIBUTING.md 4장).

## 컴포넌트

### `frontend/src/app/fonts.ts`
```ts
export const fontVariables: string; // "<jakarta.variable> <jetbrainsMono.variable>"
```

### `Sidebar` — `frontend/src/components/sidebar.tsx` (client, `usePathname`)
- props 없음.
- 구성: `<nav aria-label="주 메뉴">` 안에 로고 `next/image`(`src="/logo.svg"`, `alt="TrackSync"`; SVG라 최적화 없이 `<img>`로 나온다) +
  텍스트 "TrackSync", 메뉴 2개.

| 메뉴 | 대상 | 현재 위치 | 비활성 |
|---|---|---|---|
| 업로드 & 분석 | `<Link href="/">` | 경로가 `/` | — |
| 분석 결과 | 링크 아님 (결과 목록 페이지가 없다) | 경로가 `/jobs/`로 시작 | 그 외 경로에서 `aria-disabled="true"`, 툴팁 "작업 목록에서 결과를 선택하세요" |

- 현재 위치 항목: `aria-current="page"`, primary 토큰 배경.
- ≥768px: 왼쪽 고정 280px 세로. <768px: 상단 가로 메뉴. **→ <768px 배치는 [008 계약 "앱 셸 변경"](../008-login-page/contract.md)으로 대체됨 (로고+계정 동작 한 줄, 메뉴 두 항목 한 줄).**

### `Topbar` — `frontend/src/components/topbar.tsx` (client)
| 상태 | 보이는 것 |
|---|---|
| 로딩 | 자리만 차지하는 빈 영역 (깜박임 방지) |
| 로그인 | 이메일 + 버튼 "로그아웃" (이메일은 768px 미만에서 숨김 — 008) |
| 비로그인 (401·네트워크 오류·응답 모양 불일치) | 링크 "로그인" → `/login` |

- `/auth/me` 200 본문은 타입 가드(`isMe`: `id`가 number, `email`이 string인 객체)로 좁힌다 (CONTRIBUTING.md 3.1). 가드를 통과하지 못하면 비로그인으로 본다. (008에서 `isMe`·`API_URL`·`Me`는 `frontend/src/lib/auth.ts`의 `fetchMe`로 옮겨 로그인 화면과 공용.)
- "로그아웃" 클릭 → `POST /auth/logout` → 성공·실패(네트워크 오류)와 관계없이 `router.push("/login")`.

### `RootLayout` — `frontend/src/app/layout.tsx`
- `<html lang="ko" className={fontVariables}>`, 본문 = `Sidebar` + (`Topbar` + `children`).
  > 2026-10-11 025에서 갱신: 셸(`Sidebar` + `Topbar` + 본문 래퍼와 그 그리드)은 `components/app-shell.tsx`의 `AppShell`로 옮겨, **`/login`은 셸 없이** 그려진다.
  > 그 밖의 모든 경로는 그대로다. 상단바의 "로그인" 링크(비로그인)는 `/login` 밖의 화면에서만 보인다. ([025 계약](../025-cleanup-bundle/contract.md#login-셸-없음-006008-계약에서-갱신))
- `metadata = { title: "TrackSync", description: "노래방송 다시보기의 셋리스트를 유튜브 댓글용 타임스탬프로" }`
- 기존 `Nav`는 지운다. 로고 파일 `frontend/public/logo.svg` ← `docs/design/logo.svg`.
