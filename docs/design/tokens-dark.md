---
name: TrackSync Studio Dark
colors:
  surface: '#16140f'
  background: '#16140f'
  on-background: '#ece5d8'
  surface-container-lowest: '#0f0d0a'
  surface-container-low: '#1d1a15'
  surface-container: '#25211b'
  surface-container-high: '#2f2a23'
  surface-container-highest: '#3a342c'
  on-surface: '#ece5d8'
  on-surface-variant: '#bfb6a4'
  outline: '#8d8473'
  outline-variant: '#4b453a'
  primary: '#f0a53a'
  on-primary: '#2b1900'
  primary-container: '#6b4208'
  on-primary-container: '#ffdcae'
  secondary: '#7fb4de'
  on-secondary: '#07263d'
  tertiary: '#6fcf9f'
  on-tertiary: '#00311e'
  error: '#ff8a7a'
  on-error: '#4a0903'
  error-container: '#7a1e14'
  on-error-container: '#ffdad4'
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

## 컨셉: 스튜디오 팔레트 (다크)

방송 부스의 조명 아래 믹서 콘솔을 보는 느낌이다. 푸른 기가 도는 "AI 대시보드" 어둠 대신 **따뜻한 먹색**(약간 갈색 기운이 도는 회색) 바탕에 **크림색** 글자를 쓴다.
강조는 VU 미터와 진공관 불빛의 **앰버** 하나가 맡는다. 보라·인디고·시안, 네온 광채, 그라데이션은 쓰지 않는다.

## 색

| 역할 | 토큰 | 값 | 어디에 |
|---|---|---|---|
| 바탕 | `background`·`surface` | `#16140f` | 페이지, 사이드바 |
| 바탕 단계 | `surface-container-lowest` → `highest` | `#0f0d0a` … `#3a342c` | 입력칸(가장 어두움) → 카드 → 호버·선택 |
| 글자 | `on-surface` / `on-surface-variant` | `#ece5d8` / `#bfb6a4` | 본문 / 보조·메타 |
| 선 | `outline` / `outline-variant` | `#8d8473` / `#4b453a` | 로고 테두리·입력 경계 / 구분선 |
| 주 동작·진행 중 | `primary` | `#f0a53a` (앰버) | 버튼, 현재 위치, 진행 중 상태 |
| 완료 | `tertiary` | `#6fcf9f` (눌러 쓴 치지직 초록) | 완료 표시, 복사 성공 |
| 해야 할 일 | `secondary` | `#7fb4de` (테이프 라벨 청색) | 부분 완료, 곡명이 비어 있는 트랙 |
| 실패 | `error` | `#ff8a7a` (유튜브 빨강 계열 산호) | 오류, 삭제 |

글자 토큰은 `background`~`surface-container` 위에서 4.5:1 이상이다(계약의 대비 표).

## 타이포그래피

본문·제목은 Plus Jakarta Sans, 타임스탬프·수치는 JetBrains Mono. 숫자는 항상 `font-variant-numeric: tabular-nums`. (위 `typography` 블록은 와이어프레임 원본 그대로다.)

## 레이아웃·간격

768px 미만은 단일 열, 이상은 왼쪽 사이드바(280px) + 본문. 간격은 4px 단위(`space-xs`~`space-xl`). 위 `spacing` 블록 그대로.

## 깊이

그림자·광채 대신 **표면 단계**와 1px 구분선으로 깊이를 만든다: 바탕 → `container-low`(카드) → `container-high`(호버). 흐림 효과(`backdrop-filter`)와 색 광채는 쓰지 않는다.

## 모양

버튼·입력칸 `0.5rem`, 패널 `1rem`, 상태 알약 `9999px`. 위 `rounded` 블록 그대로.
