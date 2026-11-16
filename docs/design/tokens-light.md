---
name: TrackSync Studio Light
colors:
  surface: '#f6f1e7'
  background: '#f6f1e7'
  on-background: '#211d17'
  surface-container-lowest: '#fffdf8'
  surface-container-low: '#f0eadd'
  surface-container: '#e9e1d1'
  surface-container-high: '#e0d7c4'
  surface-container-highest: '#d6ccb6'
  on-surface: '#211d17'
  on-surface-variant: '#5a5243'
  outline: '#7d7362'
  outline-variant: '#cfc5b0'
  primary: '#9a4b05'
  on-primary: '#ffffff'
  primary-container: '#f4c27c'
  on-primary-container: '#3a2200'
  secondary: '#255f86'
  on-secondary: '#ffffff'
  tertiary: '#1c6a44'
  on-tertiary: '#ffffff'
  error: '#b3261e'
  on-error: '#ffffff'
  error-container: '#f9dcd7'
  on-error-container: '#5c0f0a'
typography:
  display:
    fontFamily: Plus Jakarta Sans
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.02em
  display-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  body-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  label-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 13px
    fontWeight: '600'
    lineHeight: 18px
    letterSpacing: 0.01em
  label-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 14px
    letterSpacing: 0.02em
  mono-metric:
    fontFamily: JetBrains Mono
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
    letterSpacing: -0.02em
  mono-timestamp:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1.25rem
  gutter-desktop: 1.5rem
  margin: 1rem
  margin-tablet: 1.5rem
  margin-desktop: 2.5rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2.5rem
---

> 색 값의 기준은 `frontend/src/app/globals.css`이고 이 파일은 그 사본이다(`frontend/src/app/design-tokens-doc.test.ts`가 같은지 확인한다).
> 컨셉·색 역할·대비 값은 [030 스펙](../../specs/030-studio-palette/spec.md)과 [계약](../../specs/030-studio-palette/contract.md)이 기준이다.
> 이 파일은 와이어프레임(Stitch) 원본의 보라·시안 팔레트를 대체한다. 와이어프레임 PNG의 **색**은 더 이상 기준이 아니다 — 레이아웃·구성만 기준이다.
> 어떤 화면·요소를 쓰고 빼는지는 [DESIGN.md 11장](../../DESIGN.md#11-ui-설계)이 기준이다.

## 컨셉: 스튜디오 팔레트 (라이트)

같은 스튜디오를 낮에 보는 모습이다. 차가운 청백색 대신 **종이색**(따뜻한 크림) 바탕에 **잉크색** 글자를 쓰고, 강조는 다크와 같은 앰버 계열을 **진하게 눌러**(번트 앰버) 종이 위에서 읽히게 한다.
보라·인디고·시안, 그라데이션, 광채는 쓰지 않는다.

## 색

| 역할 | 토큰 | 값 | 어디에 |
|---|---|---|---|
| 바탕 | `background`·`surface` | `#f6f1e7` | 페이지, 사이드바 |
| 바탕 단계 | `surface-container-lowest` → `highest` | `#fffdf8` … `#d6ccb6` | 입력칸(가장 밝음) → 카드 → 호버·선택 |
| 글자 | `on-surface` / `on-surface-variant` | `#211d17` / `#5a5243` | 본문 / 보조·메타 |
| 선 | `outline` / `outline-variant` | `#7d7362` / `#cfc5b0` | 로고 테두리·입력 경계 / 구분선 |
| 주 동작·진행 중 | `primary` | `#9a4b05` (번트 앰버) | 버튼, 현재 위치, 진행 중 상태 |
| 완료 | `tertiary` | `#1c6a44` (짙은 초록) | 완료 표시, 복사 성공 |
| 해야 할 일 | `secondary` | `#255f86` (짙은 청색) | 부분 완료, 곡명이 비어 있는 트랙 |
| 실패 | `error` | `#b3261e` | 오류, 삭제 |

글자 토큰은 `background`~`surface-container` 위에서 4.5:1 이상이다(계약의 대비 표). `surface-container-high`·`highest` 위에는 강조색 글자를 쓰지 않는다.

## 타이포그래피

본문·제목은 Plus Jakarta Sans, 타임스탬프·수치는 JetBrains Mono. 숫자는 항상 `font-variant-numeric: tabular-nums`. (위 `typography` 블록은 와이어프레임 원본 그대로다.)

## 레이아웃·간격

768px 미만은 단일 열, 이상은 왼쪽 사이드바(280px) + 본문. 간격은 4px 단위(`space-xs`~`space-xl`). 위 `spacing` 블록 그대로.

## 깊이

그림자·광채 대신 **표면 단계**와 1px 구분선으로 깊이를 만든다: 바탕 → `container-lowest`(카드) → `container-high`(호버). 색 광채는 쓰지 않는다.

## 모양

버튼·입력칸 `0.5rem`, 패널 `1rem`, 상태 알약 `9999px`. 위 `rounded` 블록 그대로.
