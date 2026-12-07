---
id: "075"
title: 서비스 테마 (흰·검정 바탕 + 포인트 #B3B9F4, Pretendard, 컴포넌트 정돈)
status: Done
milestone: Post-MVP
domains: [UI]
prd: [FR-17, NFR-08, NFR-10]
depends_on: ["030", "074"]
---

# 075 서비스 테마

## 배경
실제 서비스로 내놓을 수 있게 화면을 정돈하고 싶다는 요청이 있었다(2026-12-03). 기능은 그대로 두고 UX/UI만 바꾼다.
지금 화면의 문제는 세 가지다.

- **색**: 030의 스튜디오 팔레트(종이색 `#f6f1e7`·먹색 `#16140f` 바탕 + 앰버)는 따뜻한 색감이라 "개인 도구" 느낌이 난다. 사용자가
  **흰색(라이트)·검정(다크) 바탕 + 포인트 색 `#B3B9F4`**로 정했다. 값의 기준은 `frontend/src/app/globals.css`이고
  `docs/design/tokens-*.md`는 그 사본이다(`design-tokens-doc.test.ts`).
- **글꼴**: `frontend/src/app/fonts.ts`는 라틴 글자만 Plus Jakarta Sans로 불러오고 한글은 OS 글꼴(Apple SD Gothic Neo·Noto Sans KR)로
  떨어져서, OS마다 한글 모양이 다르고 라틴과 한글의 굵기·높이가 어긋난다.
- **컴포넌트 모양이 제각각**: 같은 "주 버튼"이 `track-form.tsx`·`track-list.tsx`(2곳)·`comment-preview.tsx`·`topbar.tsx`·`submit-panel.tsx`에
  조금씩 다른 클래스 문자열로 흩어져 있고(`px-3 py-1.5`와 `px-4 py-2`가 섞임), 테두리 버튼은 `track-list.tsx`·`export-buttons.tsx`의 `BUTTON`
  상수와 `result-header.tsx` 인라인이 서로 다르다. 포커스 표시는 `job-list.tsx` 행과 `submit-panel.tsx` 파일 선택에만 있고 나머지 버튼·링크·입력칸은
  브라우저 기본값이다. 카드는 `bg-surface-container-low` 채움 + 테두리라서 흰 바탕에서 칸이 무겁다.

`#B3B9F4`(색상각 234.5°, 채도 0.75)는 흰 바탕에서 대비가 **1.88:1**이라 글자나 흰 글자 버튼에 쓸 수 없고, 검정 바탕에서는 11.16:1이다.
그래서 사용자 결정으로 **주 버튼은 흑백**(라이트 검정, 다크 흰색)으로 하고, `#B3B9F4`는 선택·강조 **채움**(검정 글자 10.5:1)에 쓴다.
라이트에서 포인트 색을 글자·선으로 써야 할 때는 같은 색상각의 진한 톤 `#454DBA`(흰 바탕 6.95:1)를 쓴다.

레이아웃 구조(좌측 사이드바 + 상단바, 768px 미만 단일 열), 화면 구성, 문구, 동작은 바꾸지 않는다(사용자 결정).
라이트·다크 수동 전환도 하지 않는다. 계속 OS 설정을 따른다(FR-17).

## 사용자 스토리
- 스트리머로서 처음 들어왔을 때 정돈된 서비스처럼 보여서 믿고 영상을 맡기고 싶다.
- 키보드 사용자로서 지금 어디에 포커스가 있는지 모든 버튼·링크·입력칸에서 보고 싶다.

## 요구사항
- R1. **색 토큰.** `globals.css`의 `--color-*`는 [contract.md](contract.md#디자인-토큰-값)의 표와 같다. 006의 토큰 24개 이름을 유지하고 `warning` 하나를 더한다.
  라이트는 `@theme static`, 다크는 `prefers-color-scheme: dark` 블록이고 두 블록의 이름 집합이 같다. 바탕(`background`)은 라이트 `#ffffff`, 다크 `#000000`이다.
- R2. **색 역할.** `primary` = 흑백 주 동작, `primary-container` = 포인트 채움(`#B3B9F4`, 선택 상태), `secondary` = 포인트 글자·선(진행 중·링크·포커스·진행 바·해야 할 일),
  `tertiary` = 완료, `warning` = 부분 완료, `error` = 실패. 진행 중(`secondary`)과 부분 완료(`warning`)는 다른 색이다.
  색만으로 상태를 구분하지 않는다: 상태에는 항상 글자 라벨이 같이 있다(지금 그대로).
- R3. **접근성.** 글자 토큰(`on-surface`, `on-surface-variant`, `primary`, `secondary`, `tertiary`, `warning`, `error`)은
  `background`·`surface-container-lowest`·`surface-container-low`·`surface-container` 위에서 4.5:1 이상이고, `on-X`는 `X`와 4.5:1 이상,
  `outline`은 `background`·`surface-container-low`와 3:1 이상이다(030 R4 유지 + `warning`·`primary-container` 짝 추가). (NFR-08)
- R4. **보라 대역 금지 유지.** 채도가 있는 토큰(채도 > 0.15)의 색상각은 [250°, 320°]에 없다. 포인트 색이 보라 쪽으로 번지지 않게 하는 장치다(030 AC-3 유지).
- R5. **포커스 표시.** 모든 버튼·링크·입력칸·탭·클릭 가능한 행은 키보드 포커스(`:focus-visible`)에서 `secondary` 색 2px 외곽선을 보인다. (NFR-08)
- R6. **컴포넌트 클래스 한 곳.** 주 버튼·테두리 버튼·글자 링크·입력칸·카드의 클래스는 `frontend/src/components/ui.ts`의 상수 한 벌에서 가져온다.
  컴포넌트 파일에 `bg-primary` 버튼 클래스 문자열을 따로 쓰지 않는다(상수와 다른 버튼 모양이 생기지 않게).
- R7. **글꼴.** 본문·제목은 Pretendard(가변, SIL OFL 1.1, 저장소에 woff2 파일 + 라이선스 포함, `next/font/local`)로 한글·라틴을 같이 그린다.
  타임스탬프·댓글 미리보기는 JetBrains Mono 그대로. 숫자는 `tabular-nums` 그대로. Plus Jakarta Sans는 뺀다.
- R8. **로고.** `logo.svg`는 그라데이션 없이 타일 `#0a0a0a`, 막대 `#b3b9f4`, 점 `#fafafa` 세 색만 쓴다. `docs/design/logo.svg`가 원본이고 `frontend/public/logo.svg`는 같은 파일이다.
- R9. **화면별 정돈.** [contract.md "화면별 변경"](contract.md#화면별-변경)대로 사이드바·상단바·업로드·작업 목록·로그인·결과 화면의 색·여백·모서리·테두리·상태 표시를 바꾼다.
  구조·문구·접근 가능한 이름(role/label)·동작은 바꾸지 않는다. 기존 e2e는 셀렉터를 고치지 않고 통과한다(색 값을 확인하는 `theme.spec.ts` 제외).
- R10. **회귀 없음.** 컴포넌트·페이지(`*.tsx`)에 `#rrggbb`·`rgb(`·`hsl(` 색 리터럴을 쓰지 않는다(030 AC-5 유지). 기능·API·데이터는 바꾸지 않는다.
- R11. **문서.** `docs/design/tokens-light.md`·`tokens-dark.md`(이름 "TrackSync Service Light/Dark", 값, `typography`의 글꼴 이름), DESIGN.md 11장 "디자인 시스템",
  PRD FR-17이 이 테마를 설명한다. 030 스튜디오 팔레트는 대체됐다고 적는다.
- R12. 화면에 실제로 적용된다: 브라우저가 라이트·다크에서 이 팔레트와 글꼴을 그린다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `globals.css`, Then 라이트·다크 블록의 `--color-*` 값이 contract.md 표와 같고, 두 블록의 이름 집합이 같으며 006 필수 토큰 24개와 `warning`을 포함한다 | R1 | unit |
| AC-2 | Given 라이트·다크 토큰, Then R3의 글자 대비(4.5:1)·`on-X` 짝 대비(`primary`·`primary-container`·`secondary`·`tertiary`·`error`·`error-container`, 4.5:1)·`outline` 대비(3:1)를 모두 만족한다 | R3 | unit |
| AC-3 | Given 모든 `--color-*` 값, Then 채도 > 0.15인 색의 색상각이 [250°, 320°]에 없다 | R4 | unit |
| AC-4 | Given `JOB_STATUS`(`lib/job-status.ts`), Then 진행 중 세 상태는 `text-secondary`, `partial`은 `text-warning`, `done`은 `text-tertiary`, `failed`는 `text-error`, `queued`는 `text-on-surface-variant`이다 | R2 | unit |
| AC-5 | Given `components/ui.ts`, Then `BUTTON_PRIMARY`·`BUTTON_OUTLINE`·`LINK`·`INPUT` 상수가 contract의 클래스를 갖고 모두 `focus-visible:outline-secondary`를 포함한다 | R5, R6 | unit |
| AC-6 | Given `frontend/src`의 컴포넌트·페이지(`*.tsx`, 테스트 제외), Then `ui.ts` 밖에서 `bg-primary`와 `text-on-primary`가 같은 `className`에 함께 나오지 않는다 | R6 | unit |
| AC-7 | Given 사이드바·상단바·제출 패널·작업 목록·트랙 목록·트랙 폼·결과 헤더·내보내기·댓글 미리보기·로그인 화면을 렌더링, When 각 버튼·링크·입력칸·탭을 찾으면, Then 클래스에 `focus-visible:outline-secondary`가 있다 | R5 | unit |
| AC-8 | Given `fonts.ts`, Then `fontVariables`가 Pretendard(`next/font/local`, `src/app/fonts/PretendardVariable.woff2`)와 JetBrains Mono 변수 클래스를 함께 내보내고, `globals.css`의 `--font-sans` 첫 글꼴이 Pretendard 변수이며 Plus Jakarta Sans가 없다. 같은 폴더에 OFL 라이선스 파일이 있다 | R7 | unit |
| AC-9 | Given `frontend/public/logo.svg`와 `docs/design/logo.svg`, Then 두 파일이 같고 그라데이션이 없으며 hex 색은 `#0a0a0a`·`#b3b9f4`·`#fafafa`뿐이다 | R8 | unit |
| AC-10 | Given 현재 메뉴(사이드바)와 선택된 탭(제출 패널), Then `bg-primary-container text-on-primary-container`로 칠해진다. 진행 바 채움은 `bg-secondary`다 | R2, R9 | unit |
| AC-11 | Given `frontend/src`의 `*.tsx`(테스트 제외), Then `#rrggbb`·`rgb(`·`hsl(` 색 리터럴이 없다 | R10 | unit |
| AC-12 | Given `docs/design/tokens-light.md`·`tokens-dark.md`, Then 토큰 25개의 값이 `globals.css`와 같다 | R11 | unit |
| AC-13 | Given 실제 프런트(브라우저), When `colorScheme`을 `light`·`dark`로 `/login`을 열면, Then `body` 배경이 `rgb(255, 255, 255)`·`rgb(0, 0, 0)`이고, `--color-primary-container`가 `#b3b9f4`이며, `body`의 계산된 `font-family`에 Pretendard 변수 글꼴이 들어 있고, 콘솔 오류가 없다(비로그인 `/auth/me` 401 제외) | R1, R7, R12 | e2e |
| AC-14 | Given 실제 프런트·백엔드로 도는 기존 Playwright 스펙 전체, Then 셀렉터를 고치지 않고 통과한다(`theme.spec.ts`의 색·글꼴 기대값만 이 스펙 값으로 바뀜) | R9, R10 | e2e |
| AC-15 | Given 갱신된 문서, Then DESIGN.md 11장·PRD FR-17·`docs/design/tokens-*.md` 머리말이 새 테마(흰·검정 바탕, 포인트 `#B3B9F4`, 흑백 주 버튼, Pretendard)를 설명하고 030을 대체했다고 적는다 | R11 | 문서 (spec-verify에서 확인) |
| AC-16 | Given 로그인·홈(빈 목록·목록 있음)·결과 화면을 라이트·다크 × 1280·375px로 띄워 봄, Then 바탕이 흰색·검정이고, 주 버튼이 흑백, 현재 메뉴·선택 탭이 포인트 채움이며, 상태(진행·완료·부분 완료·실패)가 구분되고, 키보드 Tab으로 포커스 외곽선이 보이며, 375px에서 가로 스크롤이 없다 | R2, R5, R9 | 문서 (spec-verify에서 스크린샷) |

## 계약
[contract.md](contract.md). API·도메인 계약 변경 없음.

## 데이터 변경
없음.

## 범위 밖
- 라이트·다크 수동 전환 버튼과 선택 저장(백로그 그대로, 사용자 결정).
- 레이아웃 구조 변경(사이드바 → 상단 내비 등), 새 화면, 문구 변경, 기능 추가(사용자 결정).
- 그림자·애니메이션 체계, 아이콘 세트 도입(Material Symbols는 지금도 쓰지 않는다).
- Google 로고(`google-g.svg`)의 브랜드 색.
- 와이어프레임 PNG 재제작.

## 미결 사항
없음. 사용자 결정(2026-12-03): 주 버튼 흑백 + 포인트 채움, 사이드바 구조 유지, Pretendard로 통일, 테마 수동 전환은 제외.
나머지 색 값은 대비 계산으로 정했다(contract.md). 마음에 안 들면 contract.md 표의 값만 바꾸면 된다.

## 검증 기록

2026-12-03 · `9901834..HEAD` (구현 첫 커밋 `4878159`, 계약 보정 `34c98a3`·태스크 `9837f52` 포함).

- 백엔드(변경 없음, 회귀 확인): ruff·format·mypy 통과, unit 828 passed, integration 194 passed, 전체 `1022 passed, 8 deselected`, `Required test coverage of 100% reached. Total coverage: 100.00%` (TOTAL 3469 stmts / 718 branches, 미스 0), e2e 8 passed.
- 프론트: ESLint·`tsc --noEmit`·`next build` 통과. Vitest 39개 파일 / `248 passed` 테스트, 커버리지 Statements 100% (630/630) · Branches 100% (561/561) · Functions 100% (180/180) · Lines 100% (548/548). Playwright 30개 통과(기존 스펙 셀렉터 변경 없음, `theme.spec.ts` 기대값만 바뀜).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `globals.test.ts` "uses the service palette values in the light and dark blocks", "defines every required token", "defines the same --color-* names…" | 통과 |
| AC-2 | `globals.test.ts` "keeps text tokens at 4.5:1 on their surfaces and outlines at 3:1" (`warning` 포함) | 통과 |
| AC-3 | `globals.test.ts` "has no purple or indigo token" | 통과 |
| AC-4 | `result-header.test.tsx` "shows the shared status word, colored by its role, for every status" | 통과 |
| AC-5 | `components/ui.test.ts` | 통과 |
| AC-6 | `app/ui-classes.test.ts` | 통과 |
| AC-7 | `sidebar`·`topbar`·`submit-panel`·`job-list`·`login/page`·`result-header`·`job-view`·`export-buttons`·`result-area`·`comment-preview`·`track-form`·`track-list` 테스트의 새 `it` (T5~T18) | 통과 |
| AC-8 | `fonts.test.ts` | 통과 |
| AC-9 | `logo-asset.test.ts` | 통과 |
| AC-10 | `sidebar.test.tsx`, `submit-panel.test.tsx`, `job-list.test.tsx`, `job-progress.test.tsx` | 통과 |
| AC-11 | `no-color-literals.test.ts` | 통과 |
| AC-12 | `design-tokens-doc.test.ts` | 통과 |
| AC-13 | `e2e/theme.spec.ts` 라이트·다크 | 통과 (`body` 배경 `rgb(255, 255, 255)`·`rgb(0, 0, 0)`, `--color-primary-container` `#b3b9f4`, `--font-pretendard`의 첫 글꼴이 `body` `font-family`에 있음, 콘솔 오류 없음) |
| AC-14 | Playwright 30개 전체 | 통과 |
| AC-15 | 문서 확인: DESIGN.md 11장, PRD FR-17, `tokens-light.md`·`tokens-dark.md` 머리말이 새 테마(흰·검정 바탕, `#B3B9F4`, 흑백 주 버튼, Pretendard)를 설명하고 030을 대체했다고 적음 | 통과 |
| AC-16 | 아래 화면 확인 | 통과 (확인 못 한 것은 아래) |

**계약 대조**: API·도메인·데이터 변경 없음(백엔드 diff 없음). 색 토큰 25개는 `globals.css`·`tokens-*.md`·계약 표가 테스트로 일치하고, `ui.ts` 상수는 계약의 클래스 집합이다(`LINK`의 `rounded-sm` 위치만 다름). 계약과 다르게 만든 한 곳은 로고 테두리로, 구현 전에 계약을 고쳤다(`34c98a3`: `ring-outline` 유지, `logo.test.tsx`의 3:1 요구). 계약이 정하지 않아 같은 역할 규칙(R2)으로 정한 곳: 트랙 추가 종류 토글의 눌린 상태는 포인트 채움, 빈 트랙 목록·빈 작업 목록은 같은 점선 안내 칸, 결과 영역 바깥 카드는 `CARD p-4 md:p-6`(안쪽 카드와 테두리가 겹침), 삭제 버튼 글자색은 `BUTTON_OUTLINE_SM`의 `text-on-surface`를 `text-error`로 바꾼 한 벌. 3.1 설계 원칙: diff에 `any`·`@ts-ignore`·문자열 상태 리터럴·새 단일 구현 추상화 없음.

**화면 확인** (Playwright Chromium, 임시 스펙으로 찍고 커밋하지 않음; 저장 위치 `/private/tmp/claude-501/-Users-buschanny-toy-setlister/1aade9aa-62c3-4646-b51c-5d6a8335df62/scratchpad/075/screens/`):
- 실제 e2e 서버(`data/e2e.db`, 프로덕션 빌드)에서: 로그인 화면(라이트·다크 × 1280·375, 오류 알림), 비로그인 홈, 결과 화면(업로드한 실제 작업 + 트랙 2개, 라이트·다크 × 1280·375, 삭제 확인·편집 폼 상태).
- 작업 목록은 `GET /jobs`를 mock해서(대기·다운로드 중·분석 중 2/5·완료 18곡·부분 완료 12곡·실패, 빈 목록) 여섯 상태를 한 화면에서 비교했다. 결과 화면의 진행 중·부분 완료·실패 상태도 `GET /jobs/{id}`만 mock했고 타임라인은 실제 작업이다.
- 바탕 흰색·검정, 주 버튼 흑백, 현재 메뉴·선택 탭 포인트 채움, 상태 다섯 가지가 색과 라벨·점으로 구분됨을 눈으로 확인했다. 부분 완료(앰버)와 진행 중(포인트)이 구분된다.
- 키보드 Tab: 사이드바 링크, 로그아웃, 탭 둘, 입력칸, 작업 행, 결과 화면의 복사·종류 토글·입력칸·추가·수정·삭제까지 매 정지점에서 `outline` 2px solid가 `secondary` 값(라이트 `rgb(69, 77, 186)`, 다크 `rgb(179, 185, 244)`)임을 계산된 스타일로 확인하고 스크린샷을 남겼다.
- 가로 스크롤: 로그인·홈(빈·목록)·결과 × 라이트·다크 × 1280·375 모두 `scrollWidth - innerWidth` = 0. 콘솔 오류 없음(비로그인 `/auth/me` 401 제외).
- 확인 못 함: 마우스 호버 상태(스크린샷으로 찍지 않음), 실제 Google 로그인 이후 화면, YouTube 플레이어가 있는 결과 화면(업로드 작업만 사용), 실제 썸네일 이미지(`thumbnailUrl` null), Safari·Firefox.
