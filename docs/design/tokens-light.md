---
name: TrackSync Service Light
colors:
  surface: '#ffffff'
  background: '#ffffff'
  on-background: '#0a0a0a'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#fafafa'
  surface-container: '#f4f4f5'
  surface-container-high: '#e4e4e7'
  surface-container-highest: '#d4d4d8'
  on-surface: '#0a0a0a'
  on-surface-variant: '#52525b'
  outline: '#71717a'
  outline-variant: '#e4e4e7'
  primary: '#0a0a0a'
  on-primary: '#ffffff'
  primary-container: '#b3b9f4'
  on-primary-container: '#0a0a0a'
  secondary: '#454dba'
  on-secondary: '#ffffff'
  tertiary: '#15803d'
  on-tertiary: '#ffffff'
  warning: '#b45309'
  error: '#b91c1c'
  on-error: '#ffffff'
  error-container: '#fee2e2'
  on-error-container: '#7f1d1d'
typography:
  display:
    fontFamily: Pretendard
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.02em
  display-mobile:
    fontFamily: Pretendard
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-lg:
    fontFamily: Pretendard
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg-mobile:
    fontFamily: Pretendard
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Pretendard
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Pretendard
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  body-lg:
    fontFamily: Pretendard
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Pretendard
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Pretendard
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  label-md:
    fontFamily: Pretendard
    fontSize: 13px
    fontWeight: '600'
    lineHeight: 18px
    letterSpacing: 0.01em
  label-sm:
    fontFamily: Pretendard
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
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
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
> 컨셉·색 역할·대비 값은 [075 스펙](../../specs/075-service-theme/spec.md)과 [계약](../../specs/075-service-theme/contract.md)이 기준이다.
> 이 파일은 [030 스튜디오 팔레트](../../specs/030-studio-palette/spec.md)(종이색·먹색 바탕 + 앰버)를 대체한다. 와이어프레임 PNG의 **색**은 더 이상 기준이 아니다 — 레이아웃·구성만 기준이다.
> 어떤 화면·요소를 쓰고 빼는지는 [DESIGN.md 11장](../../DESIGN.md#11-ui-설계)이 기준이다.

## 컨셉: 서비스 테마 (라이트)

**흰 바탕 위의 포인트 하나.** 바탕은 흰색(`#ffffff`), 글자는 거의 검정(`#0a0a0a`), 그 사이는 회색 단계(zinc)다. 색은 포인트 `#B3B9F4`(밝은 페리윙클) 하나만 강조에 쓴다.
주 동작은 **검정 버튼**(흰 글자)이다. 포인트 `#B3B9F4`는 흰 바탕에서 대비가 1.88:1이라 글자·선으로 못 쓰고 **채움**(현재 메뉴, 선택 탭; 위 글자는 검정 10.5:1)으로만 쓴다.
글자·선이 필요할 때는 같은 색상각의 진한 톤 `secondary` `#454dba`(6.95:1)를 쓴다. 보라 대역(색상각 250°~320°)·그라데이션·광채는 쓰지 않는다.

## 색

| 역할 | 토큰 | 값 | 어디에 |
|---|---|---|---|
| 바탕 | `background`·`surface` | `#ffffff` | 페이지, 사이드바, 상단바 |
| 바탕 단계 | `surface-container-lowest` → `highest` | `#ffffff` … `#d4d4d8` | 입력칸·카드 → 행 호버·보조 칸 → 탭 트랙·버튼 호버 → 진행 바 트랙 |
| 글자 | `on-surface` / `on-surface-variant` | `#0a0a0a` / `#52525b` | 본문 / 보조·메타·비활성 메뉴 |
| 선 | `outline` / `outline-variant` | `#71717a` / `#e4e4e7` | 로고 테두리·파일 놓기 점선 / 카드·입력칸·버튼 테두리, 구분선 |
| 주 동작 | `primary` / `on-primary` | `#0a0a0a` / `#ffffff` | 주 버튼 (흑백 반전) |
| 포인트 채움 | `primary-container` / `on-primary-container` | `#b3b9f4` / `#0a0a0a` | 현재 메뉴, 선택된 탭 |
| 포인트 글자·선 | `secondary` | `#454dba` | 진행 중, 링크, 포커스 링, 진행 바, 타임스탬프, 해야 할 일 |
| 완료 | `tertiary` | `#15803d` | 완료, 복사 성공 |
| 부분 완료 | `warning` | `#b45309` | 부분 완료 |
| 실패 | `error` / `error-container` | `#b91c1c` / `#fee2e2` | 실패·오류·삭제 / 오류 알림 칸 |

글자 토큰은 `background`~`surface-container` 위에서 4.5:1 이상이다(계약의 대비 표). `surface-container-high`·`highest` 위에는 글자를 올리지 않는다.

## 타이포그래피

본문·제목은 Pretendard(가변, SIL OFL 1.1), 타임스탬프·댓글 미리보기는 JetBrains Mono. 숫자는 항상 `font-variant-numeric: tabular-nums`. (위 `typography` 블록의 글꼴 이름은 Pretendard이고 크기 단계는 와이어프레임 원본 그대로다.)

## 레이아웃·간격

768px 미만은 단일 열, 이상은 왼쪽 사이드바(280px) + 본문. 간격은 4px 단위(`space-xs`~`space-xl`). 위 `spacing` 블록 그대로.

## 깊이

그림자·광채 대신 **1px 테두리**(`outline-variant`)와 회색 표면 단계로 깊이를 만든다: 바탕 → 카드(`container-lowest` + 테두리) → 호버(`container-low`·`container`).

## 모양

버튼·입력칸·탭 `0.5rem`(`rounded-lg`), 카드·패널 `0.75rem`(`rounded-xl`), 상태 알약 `9999px`. 위 `rounded` 블록 그대로.
