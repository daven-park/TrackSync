---
id: "030"
title: 색 체계 재설계 (스튜디오 팔레트: 따뜻한 먹색·앰버, 라이트·다크 공통)
status: Done
milestone: M2
domains: [UI]
prd: [FR-17, NFR-08, NFR-10]
depends_on: ["006", "008"]
---

# 030 색 체계 재설계

## 배경
다크 테마가 "AI 서비스" 같다는 피드백(2026-11-17). 원인은 와이어프레임에서 가져온 토큰이다(`docs/design/tokens-dark.md`, 이름 그대로 "StreamTrack AI").
짙은 남색 바탕(`#0f131d`) 위에 **보라 primary(`#d0bcff`·`#a078ff`) + 시안 secondary(`#4cd7f6`)** 조합이고, 로고(`docs/design/logo.svg`)도
보라→인디고→시안 그라데이션이다. 라이트 테마(`tokens-light.md`)도 같은 보라(`#630ed4`)와 청백색 바탕이라 한 세트다.
이 조합은 생성형 AI 서비스가 흔히 쓰는 팔레트이고, 치지직·트위치·유튜브 방송 도구나 음악 도구의 느낌과 거리가 있다.

사용처는 이미 토큰으로 정리돼 있다(컴포넌트에 hex 없음, 006). `frontend/src/app/globals.css`의 값과 `docs/design/tokens-*.md`, `logo.svg`만 바꾸면 된다.
토큰의 **의미**는 그대로 둔다: `primary` = 주 동작·진행 중, `tertiary` = 완료·성공, `secondary` = "해야 할 일"(부분 완료·이름 비어 있는 트랙), `error` = 실패.

## 사용자 스토리
- 스트리머로서 서비스가 AI 도구 같지 않고 방송·음악 작업 도구처럼 보여서 편하게 쓰고 싶다.

## 요구사항
- R1. **컨셉: 스튜디오 팔레트.** 방송 부스·믹서 콘솔에서 가져온 따뜻한 중성색 + 앰버(VU 미터·진공관 불빛) 계열을 쓴다.
  보라·인디고·시안은 쓰지 않는다. 다크는 따뜻한 먹색 바탕에 크림색 글자, 라이트는 종이색 바탕에 잉크색 글자다. 두 테마가 같은 컨셉이다.
- R2. **토큰 값.** `globals.css`의 `--color-*`는 [contract.md](contract.md)의 표와 같다. 이름은 006 그대로이고 라이트(`@theme static`)·다크(`prefers-color-scheme: dark`)에 같은 이름이 있다.
- R3. **의미별 색 역할.** `primary` 앰버(주 동작·진행 중), `tertiary` 초록(완료; 치지직 계열 초록을 눌러 쓴다), `secondary` 강청(해야 할 일), `error` 산호 빨강(실패; 유튜브 빨강 계열).
  그 외 역할(링크·포커스 링)도 이 네 가지 안에서 고른다.
- R4. **접근성.** 텍스트로 쓰는 토큰(`on-surface`, `on-surface-variant`, `primary`, `secondary`, `tertiary`, `error`)은 쓰이는 표면(`background`, `surface-container-lowest/low/…`)과의 대비가 WCAG 2.1 AA 4.5:1 이상,
  `on-X`는 `X`와 4.5:1 이상이다. `outline`은 `background`·`surface-container-low`와 3:1 이상이다(008 R8 유지). (NFR-08)
- R5. **로고.** `logo.svg`는 그라데이션 없이 팔레트의 앰버와 초록만 쓴다(타일은 따뜻한 먹색). `docs/design/logo.svg`가 원본이고 `frontend/public/logo.svg`는 같은 파일이다.
- R6. **문서.** `docs/design/tokens-dark.md`·`tokens-light.md`의 색 값과 이름을 새 팔레트로 바꾸고(타이포그래피·간격·모서리는 그대로), DESIGN.md 11장 "디자인 시스템"과 PRD FR-17을 갱신한다.
  와이어프레임 PNG의 **색**은 더 이상 기준이 아니다(레이아웃·구성만 기준).
- R7. **회귀 없음.** 색 말고는 바꾸지 않는다: 레이아웃·문구·동작·폰트. 컴포넌트에 hex 색을 쓰지 않는다.
- R8. 화면에 실제로 적용된다: 브라우저가 라이트·다크에서 이 팔레트의 배경·강조색을 그린다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `globals.css`, Then 라이트·다크 블록의 `--color-*` 값이 contract.md 표와 같고, 두 블록의 이름 집합이 같으며 006 필수 토큰을 모두 포함한다 | R2 | unit |
| AC-2 | Given 라이트·다크 토큰, Then 텍스트 토큰이 `background`·`surface-container-lowest`·`surface-container-low`·`surface-container` 위에서 4.5:1 이상이고 `on-primary/secondary/tertiary/error`가 각 짝과 4.5:1 이상이며 `outline`이 `background`·`surface-container-low`와 3:1 이상이다 | R4 | unit |
| AC-3 | Given 모든 `--color-*` 값, Then 채도가 있는 색(채도 > 0.15)의 색상각이 보라·인디고 대역 [250°, 320°]에 없다 | R1 | unit |
| AC-4 | Given `frontend/public/logo.svg`와 `docs/design/logo.svg`, Then 두 파일이 같고 `linearGradient`·`radialGradient`가 없으며 hex 색은 contract의 로고 색 목록 안에 있다 | R5 | unit |
| AC-5 | Given `frontend/src`의 컴포넌트·페이지(`*.tsx`, 테스트 제외), Then `#rrggbb`·`rgb(`·`hsl(` 색 리터럴이 없다 | R7 | unit |
| AC-6 | Given `docs/design/tokens-light.md`·`tokens-dark.md`, Then 006 필수 토큰 24개의 값이 `globals.css`와 같다 | R6 | unit |
| AC-7 | Given 실제 프런트(브라우저), When `colorScheme`을 `dark`와 `light`로 열어 `/login`을 보면, Then `body` 배경색이 각 테마의 `--color-background` 값이고 Google 버튼 글자색이 `--color-on-surface`이며 콘솔 오류가 없다 | R8 | e2e |
| AC-8 | Given 갱신된 문서, Then DESIGN.md 11장·PRD FR-17·`docs/design/tokens-*.md` 머리말이 새 컨셉과 값을 설명한다 | R6 | 문서 (spec-verify에서 확인) |
| AC-9 | Given 로그인·홈·결과 화면을 라이트·다크·375px로 띄워 봄, Then 글자가 읽히고 상태 색(진행·완료·부분 완료·실패)이 구분되며 보라·시안이 남아 있지 않다 | R1, R3, R7 | 문서 (spec-verify에서 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음.

## 범위 밖
- 라이트·다크 수동 전환 버튼과 선택 저장(백로그, OS 설정을 계속 따른다).
- 폰트(Plus Jakarta Sans·JetBrains Mono) 교체, 레이아웃·모서리·그림자 변경, 와이어프레임 PNG 재제작, 새 화면.
- Google 로고(`google-g.svg`)의 브랜드 색(구글 가이드라인상 그대로 둔다).

## 미결 사항
없음. (색 값은 팔레트 컨셉이 정해진 뒤 대비 계산으로 정했다. 마음에 안 들면 contract.md 표의 값만 바꾸면 된다.)

## 검증 기록
- 날짜: 2026-11-17. 커밋 범위: `f76af6b..HEAD` (030·031 구현 커밋과 이 검증 커밋).
- 백엔드: ruff·format·mypy(53 파일) 통과. `pytest -m unit` 310 passed, `-m integration` 170 passed, 전체 `480 passed, 5 deselected`, `TOTAL 1871 0 290 0 100%`
  (`Required test coverage of 100% reached. Total coverage: 100.00%`). e2e(`-m e2e`) `5 passed`.
- 프런트엔드: lint·typecheck 통과, vitest `36 files, 227 passed`, 구문 603/603·분기 545/545·함수 173/173·라인 521/521(100%), build 통과, Playwright `28 passed`(기존 25 + 이 두 스펙의 3개).
- 수용 기준:

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | globals.test.ts "uses the studio palette values in the light and dark blocks" (+ 기존 이름 집합·필수 토큰) | 통과 |
| AC-2 | globals.test.ts "keeps text tokens at 4.5:1 on their surfaces and outlines at 3:1", logo.test.tsx(3:1) | 통과 |
| AC-3 | globals.test.ts "has no purple or indigo token" | 통과 |
| AC-4 | logo-asset.test.ts | 통과 |
| AC-5 | no-color-literals.test.ts | 통과 |
| AC-6 | design-tokens-doc.test.ts | 통과 |
| AC-7 | e2e/theme.spec.ts "paints the studio palette in light"·"in dark" | 통과 |
| AC-8 | DESIGN.md 11장·PRD FR-17·`docs/design/tokens-*.md`를 코드·계약과 대조 | 확인 |
| AC-9 | 로그인(안내 표시 상태)·홈·결과 화면을 라이트·다크 × 1280·375px로 캡처해 확인 (12장, `<scratchpad>/030/`, 커밋 안 함; 실제 e2e 백엔드·시드 사용자) | 확인 |

- 계약 대조: 토큰 값 22종(라이트·다크)이 contract.md 표와 같고 로고 색 세 개가 계약과 같다. 컴포넌트·API 변경 없음. 색 외 변경 없음(레이아웃·문구·동작).
- 화면 확인: 다크는 따뜻한 먹색 바탕에 크림 글자·앰버 강조, 라이트는 종이색 바탕에 잉크 글자·번트 앰버. 진행(앰버)·완료(초록)·실패(산호) 구분이 되고 보라·시안은 남아 있지 않다. 라이트·다크 로고 타일이 배경과 구분된다.
  375px 가로 스크롤 없음. 콘솔 오류 없음(비로그인 `/auth/me` 401 로그 제외). **확인 못 한 것**: 결과 화면의 부분 완료·실패·진행 중 상태와 곡명 비어 있는 트랙 줄은 e2e 데이터에 없어서 캡처하지 못함(토큰 대비는 테스트로 확인).
