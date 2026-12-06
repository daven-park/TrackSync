# 075 계약 — 서비스 테마 디자인

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). API·도메인·데이터는 바뀌지 않는다.
이 문서는 테마의 **디자인 기준**이다. 색 값의 기준 파일은 `frontend/src/app/globals.css`, 그 사본은 `docs/design/tokens-light.md`·`tokens-dark.md`다.

## 컨셉

**흑백 바탕 위의 포인트 하나.** 바탕과 글자는 무채색(흰·검정과 그 사이의 회색 단계)이고, 색은 `#B3B9F4`(밝은 페리윙클) 하나만 강조에 쓴다.
상태색(완료 초록·부분 완료 앰버·실패 빨강)은 상태 라벨에만 쓴다.

- 주 동작은 **흑백 반전 버튼**(라이트 검정 / 다크 흰색). 한 화면에 주 버튼은 하나가 기준이다.
- `#B3B9F4`는 **채움**으로 쓴다: 현재 메뉴, 선택된 탭. 위에 올라가는 글자는 검정 `#0a0a0a`(10.5:1).
- 포인트를 **글자·선**으로 써야 하면 `secondary`를 쓴다: 라이트 `#454DBA`(같은 색상각 235°의 진한 톤), 다크 `#B3B9F4`.
- 깊이는 그림자 대신 **1px 테두리**(`outline-variant`)와 회색 표면 단계로 만든다. 그라데이션·광채·네온은 쓰지 않는다.

## 디자인 토큰 값

`frontend/src/app/globals.css`. 이름은 006 그대로이고 `warning`을 더한다(25개).

| 토큰 | 라이트 | 다크 | 역할 |
|---|---|---|---|
| `background` · `surface` | `#ffffff` | `#000000` | 페이지, 사이드바, 상단바 |
| `on-background` · `on-surface` | `#0a0a0a` | `#fafafa` | 본문·제목 |
| `surface-container-lowest` | `#ffffff` | `#000000` | 입력칸, 카드 |
| `surface-container-low` | `#fafafa` | `#0a0a0a` | 행 호버, 보조 칸(빈 상태·안내) |
| `surface-container` | `#f4f4f5` | `#18181b` | 탭 트랙, 버튼 호버 |
| `surface-container-high` | `#e4e4e7` | `#27272a` | 진행 바 트랙 |
| `surface-container-highest` | `#d4d4d8` | `#3f3f46` | (예비) |
| `on-surface-variant` | `#52525b` | `#a1a1aa` | 보조 글자·메타·비활성 메뉴 |
| `outline` | `#71717a` | `#71717a` | 로고 테두리, 파일 놓기 점선 |
| `outline-variant` | `#e4e4e7` | `#27272a` | 카드·입력칸·버튼 테두리, 구분선 |
| `primary` | `#0a0a0a` | `#fafafa` | 주 버튼 채움 |
| `on-primary` | `#ffffff` | `#0a0a0a` | 주 버튼 글자 |
| `primary-container` | `#b3b9f4` | `#b3b9f4` | **포인트 채움**: 현재 메뉴, 선택 탭 |
| `on-primary-container` | `#0a0a0a` | `#0a0a0a` | 포인트 채움 위 글자 |
| `secondary` | `#454dba` | `#b3b9f4` | **포인트 글자·선**: 진행 중, 링크, 포커스 링, 진행 바, 재생 중, 타임스탬프, 해야 할 일 |
| `on-secondary` | `#ffffff` | `#0a0a0a` | (예비) |
| `tertiary` | `#15803d` | `#4ade80` | 완료, 복사 성공 |
| `on-tertiary` | `#ffffff` | `#052e16` | (예비) |
| `warning` | `#b45309` | `#fbbf24` | 부분 완료 |
| `error` | `#b91c1c` | `#f87171` | 실패, 오류 문구, 삭제 |
| `on-error` | `#ffffff` | `#450a0a` | (예비) |
| `error-container` | `#fee2e2` | `#7f1d1d` | 오류 알림 칸 |
| `on-error-container` | `#7f1d1d` | `#fecaca` | 오류 알림 글자 |

**대비** (WCAG 2.1, 계산값. 순서: `background` / `lowest` / `low` / `container`):

| 글자 토큰 | 라이트 | 다크 |
|---|---|---|
| `on-surface` · `primary` | 19.8 / 19.8 / 19.0 / 18.0 | 20.1 / 20.1 / 19.0 / 17.0 |
| `on-surface-variant` | 7.7 / 7.7 / 7.4 / 7.0 | 8.2 / 8.2 / 7.7 / 6.9 |
| `secondary` | 7.0 / 7.0 / 6.7 / 6.3 | 11.2 / 11.2 / 10.5 / 9.4 |
| `tertiary` | 5.0 / 5.0 / 4.8 / 4.6 | 12.1 / 12.1 / 11.4 / 10.2 |
| `warning` | 5.0 / 5.0 / 4.8 / 4.6 | 12.6 / 12.6 / 11.9 / 10.6 |
| `error` | 6.5 / 6.5 / 6.2 / 5.9 | 7.6 / 7.6 / 7.2 / 6.4 |

짝: `on-primary`/`primary` 19.8(라이트)·19.0(다크), `on-primary-container`/`primary-container` 10.5, `on-secondary`/`secondary` 7.0·10.5,
`on-tertiary`/`tertiary` 5.0·8.6, `on-error`/`error` 6.5·5.8, `on-error-container`/`error-container` 8.2·6.9.
`outline`: 라이트 4.8(`background`)·4.6(`low`), 다크 4.4·4.1.
`surface-container-high`·`highest` 위에는 글자를 올리지 않는다(라이트 `tertiary`·`warning`이 `high` 위에서 4.0).
`#B3B9F4`는 라이트 바탕에서 1.88:1이므로 **라이트에서 글자·선·아이콘으로 쓰지 않는다**(그래서 라이트 `secondary`는 `#454dba`).

색상각: `#b3b9f4` 234.5°, `#454dba` 235.9°. 둘 다 보라 대역 [250°, 320°] 밖이다(AC-3).

## 글꼴

| 용도 | 글꼴 | 불러오기 | CSS 변수 |
|---|---|---|---|
| 본문·제목(한글·라틴) | Pretendard Variable (가중치 45–920) | `next/font/local`, `frontend/src/app/fonts/PretendardVariable.woff2`, `display: "swap"` | `--font-pretendard` |
| 타임스탬프·댓글 미리보기 | JetBrains Mono | `next/font/google` (그대로) | `--font-jetbrains-mono` |

- `--font-sans: var(--font-pretendard), "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;`
- 라이선스: Pretendard는 SIL Open Font License 1.1. 원문을 `frontend/src/app/fonts/LICENSE-Pretendard.txt`로 같이 넣는다. 글꼴 파일은 공식 배포본(GitHub 릴리스 `orioncactus/pretendard`)의 `PretendardVariable.woff2`를 그대로 쓴다. npm 의존성은 더하지 않는다.
- 크기 단계(Tailwind 기본 클래스): 화면 제목 `text-2xl md:text-3xl font-bold tracking-tight`, 카드 제목 `text-lg font-semibold`, 본문 `text-base`, 보조 `text-sm text-on-surface-variant`.
  한글 줄바꿈은 지금처럼 `break-keep`.

## 모양·간격

| 요소 | 규칙 |
|---|---|
| 모서리 | 버튼·입력칸·탭 `rounded-lg`(0.5rem), 카드·패널 `rounded-xl`(0.75rem), 상태 알약 `rounded-full` |
| 테두리 | 카드·입력칸·테두리 버튼 `border border-outline-variant`. 굵은 테두리·그림자 없음 |
| 카드 | `rounded-xl border border-outline-variant bg-surface-container-lowest` (채움 대신 흰·검정 바탕 + 테두리) |
| 높이 | 주·테두리 버튼 `h-10 px-4`, 작은 버튼 `h-9 px-3 text-sm`, 입력칸 `h-10 px-3` |
| 간격 | 4px 단위. 카드 안쪽 `p-4 md:p-6`, 카드 사이 `gap-6`, 본문 최대 폭 지금 그대로(`max-w-3xl`, 결과 화면은 기존 값) |
| 비활성 | `disabled:opacity-40 disabled:cursor-not-allowed` |
| 포커스 | `focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary` (행처럼 칸을 꽉 채우는 요소는 `-outline-offset-2`) |

## 내부 인터페이스 — `frontend/src/components/ui.ts`

컴포넌트가 공유하는 클래스 문자열 상수. 함수·컴포넌트가 아니라 문자열이다(변형이 생기면 상수를 더한다).

```ts
export const FOCUS = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary";
export const BUTTON_PRIMARY = `inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 font-semibold text-on-primary hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40 ${FOCUS}`;
export const BUTTON_OUTLINE = `inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-outline-variant bg-surface-container-lowest px-4 font-semibold text-on-surface hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40 ${FOCUS}`;
export const BUTTON_PRIMARY_SM = BUTTON_PRIMARY.replace("h-10", "h-9").replace("px-4", "px-3 text-sm");
export const BUTTON_OUTLINE_SM = BUTTON_OUTLINE.replace("h-10", "h-9").replace("px-4", "px-3 text-sm");
export const LINK = `font-semibold text-secondary underline underline-offset-4 hover:no-underline ${FOCUS} rounded-sm`;
export const INPUT = `h-10 w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 text-on-surface placeholder:text-on-surface-variant focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-secondary`;
export const CARD = "rounded-xl border border-outline-variant bg-surface-container-lowest";
```

작은 버튼은 클래스를 덧붙이지 않고 `_SM` 상수로 바꿔 쓴다. 같은 속성 클래스(`h-10`과 `h-9`)가 한 요소에 겹치면 어느 쪽이 이길지 Tailwind 출력 순서가 정하기 때문이다.
tailwind-merge 같은 의존성은 더하지 않는다. 표에서 "작은 크기"라고 쓴 곳은 `_SM` 상수다.

## 화면별 변경

구조·문구·role·label은 그대로다. 아래는 클래스(모양)만의 변경이다.

### 공통 셸 (`app-shell.tsx`, `sidebar.tsx`, `topbar.tsx`, `logo.tsx`)

| 요소 | 지금 | 바꾼 뒤 |
|---|---|---|
| 사이드바 바탕 | `bg-surface-container-low` | `bg-surface` + 오른쪽 `border-outline-variant` (모바일 상단 두 줄도 `bg-surface` + 아래 테두리) |
| 메뉴 항목 | 현재 = `bg-primary text-on-primary` | 현재 = `bg-primary-container text-on-primary-container font-semibold`, 나머지 = `text-on-surface-variant hover:bg-surface-container hover:text-on-surface` + `FOCUS`. 비활성 "분석 결과"는 지금처럼 `aria-disabled` + 흐리게(호버 없음) |
| 메뉴 간격 | `md:gap-6`, `md:py-3` | `md:gap-1`, `md:py-2` (항목이 붙은 목록) |
| 상단바 | `md:h-16`, 테두리 | 그대로 + `bg-surface`. 이메일 `text-sm text-on-surface-variant` 그대로 |
| 로그아웃 | 인라인 테두리 버튼 | `BUTTON_OUTLINE` 작은 크기 |
| 로그인(상단바) | 인라인 `bg-primary` | `BUTTON_PRIMARY` 작은 크기 |
| 로고 | 앰버·초록 마크, `ring-outline` | 새 마크(아래), 테두리 `ring-1 ring-outline` 그대로. 글자 "TrackSync" `text-lg font-bold tracking-tight` |

### 업로드 & 분석 (`app/page.tsx`, `submit-panel.tsx`)

| 요소 | 바꾼 뒤 |
|---|---|
| 제목 | `text-2xl md:text-3xl font-bold tracking-tight`, 설명 `text-on-surface-variant` 그대로 |
| 패널 | `CARD p-4 md:p-6` (채움 없음) |
| 탭 트랙 | `rounded-lg bg-surface-container p-1`. 선택 탭 `bg-primary-container text-on-primary-container font-semibold`, 비선택 `text-on-surface-variant hover:text-on-surface`, 모든 탭 `FOCUS` |
| 링크 입력칸 | `INPUT` |
| 파일 놓기 칸 | `rounded-xl border border-dashed border-outline bg-surface-container-low`, 드래그 중 표시는 없음(지금 없음, 범위 밖). "파일 선택"은 `BUTTON_OUTLINE` 작은 크기 + `has-[:focus-visible]` 링을 `outline-secondary`로 |
| 분석 시작 | `BUTTON_PRIMARY` (패널의 유일한 주 버튼) |
| 오류 문구 | `text-sm text-error`, 링크는 `LINK` |

### 최근 작업 목록 (`job-list.tsx`, `job-progress.tsx`, `thumbnail.tsx`, `platform-badge.tsx`)

| 요소 | 바꾼 뒤 |
|---|---|
| 목록 칸 | `CARD` + `divide-y divide-outline-variant` |
| 행 | 호버 `bg-surface-container-low`, 포커스 `focus-visible:outline-secondary -outline-offset-2` (기존 primary → secondary) |
| 상태 | 글자 라벨 앞에 `aria-hidden` 점(`size-2 rounded-full bg-current`)을 둔다. 색은 `JOB_STATUS`의 클래스(아래) |
| 진행 바 | 트랙 `bg-surface-container-high`, 채움 `bg-secondary`, 높이 `h-1.5 rounded-full` 그대로 |
| 빈 상태·비로그인 안내 | `rounded-xl border border-dashed border-outline-variant bg-surface-container-low p-6 text-center text-on-surface-variant`, 링크 `LINK` |
| 플랫폼 배지 | `rounded-full border border-outline-variant px-2 text-xs text-on-surface-variant` |

`JOB_STATUS` 색(`lib/job-status.ts`): `queued` `text-on-surface-variant` · `downloading`·`extracting_audio`·`segmenting` `text-secondary` · `done` `text-tertiary` · `partial` `text-warning` · `failed` `text-error`.

### 로그인 (`app/login/page.tsx`)

| 요소 | 바꾼 뒤 |
|---|---|
| 소개 패널 | `rounded-xl bg-surface-container-low p-6 md:p-10` → 로고, 제목 `text-2xl md:text-3xl font-bold tracking-tight`, 설명. 패널 위쪽에 포인트 막대 `h-1 w-12 rounded-full bg-primary-container`(장식, `aria-hidden`) |
| 로그인 패널 | `CARD p-6 md:p-10` |
| Google 버튼 | `BUTTON_OUTLINE` (Google 가이드에 맞춰 흰·검정 바탕 + 테두리, 글자 `text-on-surface`). 주 버튼 흑백 채움을 쓰지 않는 유일한 시작 버튼 |
| 오류 알림 | `rounded-lg bg-error-container px-4 py-3 text-sm text-on-error-container` 그대로 |

### 결과 화면 (`job-view.tsx`, `result-header.tsx`, `result-area.tsx`, `track-list.tsx`, `track-form.tsx`, `comment-preview.tsx`, `export-buttons.tsx`, `copy-button.tsx`, `video-player.tsx`)

| 요소 | 바꾼 뒤 |
|---|---|
| 헤더 카드 | `CARD p-4 md:p-6`. 제목 `text-xl md:text-2xl font-bold tracking-tight`, 메타 줄 `text-sm text-on-surface-variant tabular-nums` |
| 헤더 버튼(다시 분석 등) | `BUTTON_OUTLINE` 작은 크기, 글자색 `text-on-surface`(기존 `text-primary` 대신) |
| 진행 상태 카드 | `CARD p-4`, 진행 바는 작업 목록과 같은 규칙 |
| 트랙 목록 | `CARD` + `divide-y divide-outline-variant`. 행 호버 `bg-surface-container-low` |
| 타임스탬프 | `font-mono tabular-nums text-secondary` (기존 `text-primary`) |
| 재생 중 행 | 행 배경 `bg-primary-container/25`, "재생 중" 라벨 `text-sm font-semibold text-secondary` |
| 곡명 비어 있음 배지 | `rounded-full border border-secondary px-2 py-0.5 text-xs font-semibold text-secondary` (해야 할 일 = 포인트) |
| 곡 추천 펼침(`summary`) | `text-sm font-semibold text-secondary` + `FOCUS` |
| 수정·삭제·취소 버튼 | `BUTTON_OUTLINE` 작은 크기. 삭제 글자 `text-error` |
| 저장·추가·복사 버튼 | `BUTTON_PRIMARY` (작은 크기 허용) |
| 트랙 폼 입력칸 | `INPUT`, 라벨 `text-sm font-medium text-on-surface` |
| 댓글 미리보기 | `rounded-xl border border-outline-variant bg-surface-container-low p-4 font-mono text-sm`. 복사 버튼 `BUTTON_PRIMARY`, 성공 표시 `text-tertiary` |
| 내보내기(TXT/CSV) | `BUTTON_OUTLINE` 작은 크기 |
| 안내·오류 링크 | `LINK` |
| 체크박스 | `accent-secondary` (기존 `accent-primary`) |

## 로고 (`docs/design/logo.svg` = `frontend/public/logo.svg`)

- 타일 `#0a0a0a`(48×48, rx 12), 막대 5개 `stroke="#b3b9f4"`, 점 `fill="#fafafa"`. 모양·좌표는 지금 그대로, 색만 바꾼다.
- 사용할 수 있는 hex는 이 세 개뿐이고 그라데이션은 없다. 다크 바탕(`#000000`)에서 타일 경계는 `Logo`의 `ring-1 ring-outline`이 만든다(`logo.test.tsx`가 이 테두리를 바탕과 3:1 이상으로 요구한다: 라이트 4.8·4.6, 다크 4.4·4.1. `outline-variant`는 1.2~1.4라서 쓰지 않는다).

## 문서 변경 (구현 태스크에서 `globals.css`와 같은 커밋)

- `docs/design/tokens-light.md`·`tokens-dark.md`: 머리말 `name`을 "TrackSync Service Light"·"TrackSync Service Dark"로, `colors`를 위 표 25개로,
  `typography`의 `fontFamily`를 Pretendard로. 본문의 컨셉·색 역할 표를 이 계약으로 바꾸고 030이 대체됐다고 적는다. `rounded`의 `lg`·`xl`은 위 모양 규칙과 맞춘다.
- DESIGN.md 11장 "디자인 시스템": 색 컨셉(흑백 + 포인트 `#B3B9F4`, 흑백 주 버튼), 타이포그래피(Pretendard), 아이콘 줄(Material Symbols는 쓰지 않음으로 정정), `ui.ts` 클래스 상수.
- PRD FR-17: 스펙 정의 커밋에서 이미 갱신한다.
