# 008 계약

## 사용하는 API
| 호출 | 용도 |
|---|---|
| `GET /auth/me` (credentials include) | 200 `{id, email}` → 홈으로, 401·네트워크 오류·모양 불일치 → 로그인 카드 |
| `GET /auth/google/login` | 브라우저 이동 (fetch 아님) |

## 내부 인터페이스 — `frontend/src/lib/auth.ts` (상단바·로그인 화면 공용)
```ts
export const API_URL: string;                 // NEXT_PUBLIC_SETLISTER_API_URL ?? "http://localhost:8000"
export type Me = { id: number; email: string };
export function fetchMe(): Promise<Me | null>; // 절대 reject하지 않는다
```
- `fetchMe`: `GET ${API_URL}/auth/me` (`credentials: "include"`). 응답이 ok이고 본문이 타입 가드(`isMe`, 모듈 안에서만 쓴다:
  `id`가 number, `email`이 string인 객체)를 통과하면 그 본문, 그 외(401·네트워크 오류·JSON 아님·모양 불일치)는 `null`.
- 006 `Topbar`가 갖고 있던 `API_URL`·`Me`·`isMe`를 옮긴 것이다. `Topbar`와 로그인 화면은 `fetchMe`만 쓴다 — `as` 단언도,
  가드 사본도 두지 않는다 (CONTRIBUTING.md 3.1).

## 화면 — `/login` (`frontend/src/app/login/page.tsx`, client)

| 상태 | 보이는 것 |
|---|---|
| 확인 중 | 소개 패널 + 로그인 카드 자리에 "로그인 상태를 확인하고 있어요" |
| 비로그인 | 소개 패널 + 로그인 카드 |
| 로그인 | 아무것도 렌더하지 않고 `router.replace("/")` |

- "계정" 제목, 이메일 표시, 로그아웃 버튼은 없다 — 상단바가 맡는다 (R6).
- 768px 미만에선 소개 패널이 카드 위로 쌓이고, 768px 이상에선 좌우 두 칸.

소개 패널 (`surface-container-low` 배경 — 로고가 놓이는 표면)
- `Logo` (마크 + "TrackSync")
- 제목: "노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요"
- 설명: "영상 링크나 파일을 올리면 노래 구간을 찾고, 유튜브 댓글에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요."

로그인 카드
- 제목: "TrackSync 시작하기"
- 링크(버튼 모양) "Google 계정으로 계속하기", `href = ${API_URL}/auth/google/login`, 앞에 Google 로고 아이콘
  (`next/image`, `src="/google-g.svg"`, `alt=""` 장식; 브랜드 색은 SVG 파일 안에 있고 컴포넌트에는 hex가 없다)
- 보조 문구: "Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요."

쓰지 않는 것: 이메일·비밀번호 입력, 회원가입 탭, 통계 카드, 후기, "핑거프린트" 표현, "계정" 제목, 로그아웃 버튼.

## `Logo` — `frontend/src/components/logo.tsx` (새 컴포넌트, `Sidebar`와 로그인 소개 패널이 공용)
```ts
export function Logo(): JSX.Element; // props 없음
```
- 마크 `next/image`(`src="/logo.svg"`, `alt="TrackSync"`, 36×36) + 텍스트 "TrackSync".
- 마크에 `rounded-[25%] ring-1 ring-outline` — SVG의 타일(`#18181B`, 모서리 12/48)은 다크 배경에 묻히므로 **타일 바깥에 테마 토큰
  경계선**을 둔다. 토큰은 `--color-outline`(라이트 `#7b7487`, 다크 `#958ea0`).
- 대비 요구(R8): `--color-outline` 대 로고가 놓이는 표면(`--color-surface-container-low`, `--color-background`) ≥ 3:1,
  라이트·다크 모두. 로고를 이 둘 밖의 표면에 놓으려면 그 표면도 AC-11 테스트에 추가한다.
- `frontend/public/logo.svg`는 바꾸지 않는다 (`docs/design/logo.svg` 그대로).

## 앱 셸 변경 (006 계약 변경 — 이 절이 006 `Sidebar`·`Topbar`·`RootLayout`의 해당 부분을 대체한다)

> 2026-10-11 025에서 갱신: 아래 그리드는 `<body>`가 아니라 `AppShell`(`components/app-shell.tsx`)이 만드는 래퍼 `div`가 갖고, `/login`에서는 이 셸이 통째로 빠진다
> (사이드바·상단바 없음, 소개 패널의 `Logo`만 남음). `/login` 외 경로의 열·행 지정과 클래스는 그대로다. 표의 `<body>`는 "셸 래퍼"로 읽는다. ([025 계약](../025-cleanup-bundle/contract.md#login-셸-없음-006008-계약에서-갱신))

DOM 순서는 `Sidebar`(nav) → `Topbar`(header) → 본문 래퍼 `div`다. `RootLayout`의 `<body>`가 두 화면 크기를 하나의 CSS 그리드로 푼다
(`Sidebar`·`Topbar`는 별개 컴포넌트로 남는다).

| | <768px | ≥768px (006과 같은 모습) |
|---|---|---|
| `<body>` | 그리드 2열(`minmax(0,1fr) auto`) × 3행(`auto auto 1fr`) | 그리드 `17.5rem 1fr` × 2행(`auto 1fr`) |
| `Sidebar` nav | `display: contents` — 안의 두 덩어리가 body 그리드의 칸이 된다 | 1열, 2행에 걸친 세로 사이드바 (`bg-surface-container-low`, 오른쪽 테두리) |
| nav 안 로고 덩어리 | 1행 1열 (왼쪽) | 사이드바 맨 위 |
| nav 안 메뉴 덩어리 | 2행, 2열에 걸침, 메뉴 두 항목이 가로 한 줄(각 `flex-1`) | 세로 목록 |
| `Topbar` header | 1행 2열 (오른쪽), 계정 동작만 | 2열 1행, 높이 4rem, 오른쪽 정렬, 이메일 + 버튼 |
| 본문 래퍼 | 3행, 2열에 걸침 | 2열 2행 |

- <768px의 1~2행이 "헤더"다 (배경 `surface-container-low`, 2행 아래 테두리). 세 번째 행은 본문이다.
- `Topbar`의 이메일 `<span>`은 `hidden md:inline` — 768px 미만에서 숨긴다. "로그아웃" 버튼·"로그인" 링크는 항상 보인다.
- 메뉴 항목의 문구·`aria-current`·`aria-disabled`·툴팁은 006과 같다. `nav`의 `aria-label="주 메뉴"`도 같다.
- 006 contract의 "≥768px: 왼쪽 고정 280px 세로. <768px: 상단 가로 메뉴"와 `Topbar`의 "로그인 → 이메일 + 버튼"은 이 절로 갱신됐다.

## e2e 수용 방법 (AC-9·AC-10, `frontend/e2e/shell.spec.ts`, 로그인 storage state)
- 375×812: 로고 `getByRole("img", {name: "TrackSync"})`, 계정 동작 `getByRole("button", {name: "로그아웃"})`, 메뉴 두 항목의 `boundingBox`.
  - 두 메뉴 항목의 `y`가 같다 (1px 이내).
  - 로고와 로그아웃 버튼의 세로 범위가 서로 겹친다 (같은 줄).
  - 메뉴의 `y`는 로고·버튼의 아래 끝 이후다 (두 번째 줄). 이 세 부류(로고, 계정 동작, 메뉴) 외에 헤더에 속한 줄이 없으며,
    본문(`h1` 등 첫 본문 요소)은 메뉴 줄 아래에서 시작한다 → 헤더는 정확히 두 줄.
  - 이메일 글자(`e2e@example.com`)는 보이지 않는다. `scrollWidth - innerWidth = 0`.
- 1280×800 (AC-10): 사이드바가 `x = 0`, 너비 280, 로고는 사이드바 안, 이메일이 보인다.
