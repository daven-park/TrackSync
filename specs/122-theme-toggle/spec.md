---
id: "122"
title: 라이트·다크 테마 수동 전환 (상단바 토글 + 설정 화면)
status: Done
milestone: Post-MVP
domains: [UI]
prd: [FR-17, NFR-08]
depends_on: ["075", "083"]
---

# 122 라이트·다크 테마 수동 전환

## 배경
075에서 서비스 테마의 라이트·다크 두 벌을 만들었지만 화면은 **OS 설정(`prefers-color-scheme`)만** 따른다.
`frontend/src/app/globals.css`의 다크 값은 `@media (prefers-color-scheme: dark) { :root { … } }` 하나뿐이라, OS가 다크인 사람은
라이트로 볼 방법이 없고 그 반대도 마찬가지다. 075 "범위 밖"에 "라이트·다크 수동 전환 버튼과 선택 저장(백로그)"으로 남겨 둔 항목이다.

사용자 결정(2026-12-23):
- **2단 토글**(라이트 ↔ 다크). 처음 방문하면 OS 설정 값으로 시작하고, 사용자가 한 번 고르면 그 테마로 **고정**한다.
- 바꾸는 곳은 **상단바**(알림 종 앞의 아이콘 버튼)와 **설정 화면**의 "화면 테마" 카드 두 곳이다.
- 선택은 **이 브라우저(localStorage)**에 기억한다. 서버·계정에는 저장하지 않는다.
- 셸이 없는 화면(로그인·공유·비밀번호)에는 버튼이 없고, 저장된 선택만 따른다.

## 사용자 스토리
- OS는 다크로 쓰지만 밝은 화면에서 타임스탬프를 확인하고 싶은 스트리머로서, 버튼 한 번으로 라이트로 바꾸고 다음에 와도 그대로이길 바란다.
- 새로 고칠 때마다 화면이 반대 테마로 번쩍이지 않기를 바란다.

## 요구사항
- R1. **CSS.** 다크 값은 두 곳에서 같은 값으로 적용된다: `@media (prefers-color-scheme: dark)` 안의 `:root:not([data-theme="light"])`와
  `:root[data-theme="dark"]`. 라이트 값은 지금처럼 `@theme static`이다. `<html data-theme>`이 없으면 OS를 따르고, `light`·`dark`면 OS와 상관없이 그 테마다.
  라이트에서는 `color-scheme: light`, 다크에서는 `color-scheme: dark`라서 스크롤바·기본 입력 컨트롤도 테마를 따른다. 토큰 이름·값(075 계약)은 바꾸지 않는다. (FR-17)
- R2. **테마 모듈.** `frontend/src/lib/theme.ts` 한 곳이 저장 키·읽기·쓰기·OS 값·적용·구독을 맡는다. localStorage가 없거나 예외를 던지거나
  값이 `light`·`dark`가 아니면 "고른 적 없음"으로 본다. 쓰기 실패도 화면 전환은 한다(그 탭에서만 유지).
- R3. **첫 그림 깜빡임 없음.** 루트 레이아웃 `<head>`의 인라인 스크립트가 React보다 먼저 저장된 값을 `<html data-theme>`에 넣는다.
  저장된 값이 없거나 잘못됐으면 아무것도 넣지 않는다. `<html>`에는 `suppressHydrationWarning`이 있다.
- R4. **지금 테마.** 저장된 값이 있으면 그 값, 없으면 OS 값이다. 고른 적이 없는 동안 OS 설정이 바뀌면 화면도 따라 바뀐다. 고른 뒤에는 OS 변경을 무시한다.
- R5. **상단바 토글.** 상단바에 아이콘 버튼 하나가 있고(로그인 여부와 상관없이), 누르면 지금 테마의 반대로 바꾸고 저장한다.
  이름(`aria-label`)은 할 일을 말한다: 라이트일 때 "다크 모드로 전환"(달 아이콘), 다크일 때 "라이트 모드로 전환"(해 아이콘).
  모양은 `BUTTON_OUTLINE_SM px-2`(설정 버튼과 같음)이고 포커스 외곽선이 있다. (NFR-08)
- R6. **설정 카드.** `/settings`에 "화면 테마" 카드가 YouTube 채널 카드 위에 있다. `radiogroup` 안에 "라이트"·"다크" 두 선택지가 있고 지금 테마가
  `aria-checked="true"`(포인트 채움)다. 고르면 그 테마로 바꾸고 저장한다. 로그인하지 않아도 쓸 수 있다.
- R7. **동기화.** 한 탭 안의 상단바 토글과 설정 카드는 같은 상태를 보여 준다. 다른 탭에서 바꾸면(`storage` 이벤트) 이 탭도 따라 바뀐다.
- R8. **문서.** PRD FR-17, DESIGN.md 11장 "테마", 와이어프레임 분석 W-11이 "처음엔 OS, 상단바·설정에서 수동 전환, 브라우저에 기억"을 설명한다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `globals.css`, Then `@media (prefers-color-scheme: dark)` 안 `:root:not([data-theme="light"])` 블록과 `:root[data-theme="dark"]` 블록이 있고 두 블록의 `--color-*` 이름·값이 같으며 075 다크 값과 같다. 두 다크 블록에 `color-scheme: dark`, 라이트 쪽 `:root`에 `color-scheme: light`가 있다 | R1 | unit |
| AC-2 | Given localStorage에 `dark`/`light`/`blue`/없음/읽기 예외, When `readStoredTheme()`, Then `dark`/`light`/`null`/`null`/`null`. Given 쓰기 예외, When `chooseTheme("dark")`, Then 던지지 않고 `<html data-theme="dark">`이 된다 | R2 | unit |
| AC-3 | Given `THEME_INIT_SCRIPT`를 실행, When 저장값이 `dark`/`light`면 Then `data-theme`이 그 값이고, 없음·잘못된 값·localStorage 예외면 Then `data-theme` 속성이 없고 예외가 나지 않는다 | R3 | unit |
| AC-4 | Given 저장값 없음, When OS가 라이트/다크, Then `currentTheme()`이 `light`/`dark`. Given 저장값 `light`·OS 다크, Then `light` | R4 | unit |
| AC-5 | Given 저장값 없음·OS 라이트로 렌더한 토글, When OS가 다크로 바뀌면 Then 버튼 이름이 "라이트 모드로 전환"이 된다. Given 저장값 `light`, When OS가 다크로 바뀌어도 Then "다크 모드로 전환"그대로다 | R4, R5 | unit |
| AC-6 | Given OS 라이트·저장값 없음인 `ThemeToggle`, When 누르면, Then `<html data-theme="dark">`, localStorage 값 `dark`, 버튼 이름 "라이트 모드로 전환". 다시 누르면 `light`로 돌아간다. 버튼 클래스에 `focus-visible:outline-secondary`가 있다 | R5 | unit |
| AC-7 | Given 로그인한 상단바와 로그인하지 않은 상단바, Then 둘 다 테마 토글 버튼이 있고, 로그인한 상단바에서는 알림 버튼보다 앞에 있다 | R5 | unit |
| AC-8 | Given 지금 테마 라이트인 `ThemeSettings`, Then "화면 테마" 제목, `radiogroup`, "라이트"가 `aria-checked="true"`. When "다크"를 누르면 Then `data-theme`이 `dark`, 저장값 `dark`, "다크"가 checked다. 선택지에 포커스 외곽선 클래스가 있다 | R6 | unit |
| AC-9 | Given 같은 화면의 `ThemeToggle`과 `ThemeSettings`, When 토글을 누르면 Then 설정 카드의 checked가 바뀐다. When 다른 탭이 저장값을 `dark`로 바꾼 `storage` 이벤트가 오면 Then 둘 다 다크를 보여 준다 | R7 | unit |
| AC-10 | Given `/settings` 페이지, Then "화면 테마" 카드가 YouTube 채널 카드보다 앞에 있고, 로그인하지 않은 상태에서도 선택지가 활성이다 | R6 | unit |
| AC-11 | Given 실제 프런트·백엔드, `colorScheme: light`로 `/`를 염, When 상단바 "다크 모드로 전환"을 누르면, Then `body` 배경이 `rgb(0, 0, 0)`. When 새로 고치면 Then 첫 응답 직후(`domcontentloaded`) `<html data-theme="dark">`이고 배경이 검정이다. When `/login`으로 가면 Then 검정 배경이다. When `/settings`에서 "라이트"를 고르면 Then 흰 배경이다. 반대로 `colorScheme: dark` + 저장값 `light`면 `/`가 흰 배경이다. 콘솔 오류 없음(비로그인 401 제외) | R1, R3, R5, R6 | e2e |
| AC-12 | Given 기존 Playwright 스펙 전체, Then 셀렉터를 고치지 않고 통과한다(`theme.spec.ts`의 OS 테마 확인 포함) | R1 | e2e |
| AC-13 | Given 갱신된 문서, Then PRD FR-17·DESIGN.md 11장 테마·W-11이 R8 내용을 적는다 | R8 | 문서 (spec-verify에서 확인) |
| AC-14 | Given 홈·결과·설정·로그인 화면을 (OS 라이트 + 다크 고정)·(OS 다크 + 라이트 고정) × 1280·375px로 띄워 봄, Then 고른 테마로 그려지고, 375px 상단바 1행에 토글이 들어가며 가로 스크롤이 없고, 키보드 Tab으로 토글·설정 선택지의 포커스 외곽선이 보인다 | R5, R6 | 문서 (spec-verify에서 스크린샷) |

## 계약
[contract.md](contract.md). API·도메인 계약 변경 없음.

## 데이터 변경
없음(서버 저장 없음, 브라우저 localStorage 키 `tracksync-theme` 하나).

## 범위 밖
- "시스템(OS)을 따르기"로 되돌리는 세 번째 선택지(사용자 결정: 2단 토글). 되돌리려면 브라우저 저장값을 지우면 된다.
- 계정·서버에 테마 저장, 기기 간 동기화.
- 로그인·공유·비밀번호 화면의 토글 버튼.
- 새 색 토큰, 토큰 값 변경, 전환 애니메이션.

## 미결 사항
없음. 사용자 결정(2026-12-23): 2단 토글, 상단바 + 설정 화면, 처음엔 OS 값. 저장 위치(localStorage)·키 이름·아이콘·문구는 이 문서에서 정했다.

## 검증 기록
2026-12-25 Windows, Node 22.24.0, Chromium. T1~T12 구현·대조 완료.

- pnpm --dir frontend lint 및 typecheck 통과. pnpm --dir frontend test --maxWorkers=3 --testTimeout=30000 결과 91 files, 500 passed. 구문 1723/1723, 분기 1520/1520, 함수 489/489, 라인 1497/1497 모두 100%. 기본 5초 제한에서 기존 파형 테스트가 시간 초과해 재실행했다. pnpm --dir frontend test:e2e 결과 임시 점검 2건 포함 53 passed, 1 failed. Windows에서 기존 stream-monitor.spec.ts의 녹화 중지가 SIGINT 오류로 실패해 AC-12 미충족. 최종 모바일 수정 뒤 테마·셸 및 임시 AC-14 점검 5 passed.
- 홈·결과·설정·로그인에서 OS와 반대로 고정한 두 테마를 375px·1280px로 검사했다. 16개 화면에서 배경색과 문서 너비를 확인하고 상단바와 설정 선택지의 키보드 포커스를 확인했다.
- 초기화 스크립트를 HTML 응답에서 제거한 대조군은 새로고침 직후 data-theme 속성이 없었다. 저장된 테마의 적용에는 첫 화면 스크립트가 필요하다.
- 2026-12-26 AC-12 재검증 완료. Windows 녹화 중지 수정(`f99d461`) 뒤 추가 임시 검사 없이 `pnpm --dir frontend test:e2e` 전체 52건이 통과했다. 기존 셀렉터는 변경하지 않았다.
