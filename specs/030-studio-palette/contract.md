# 030 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 이 스펙은 API·컴포넌트 인터페이스를 바꾸지 않는다. 바뀌는 것은 색 값과 로고 파일이다.

## 디자인 토큰 값 (`frontend/src/app/globals.css`)

이름·구조는 [006 계약](../006-app-shell/contract.md#디자인-토큰-frontendsrcappglobalscss) 그대로. 값만 아래로 바꾼다. 대비 비율은 구현 전에 계산한 값이다.

| 토큰 | 라이트 (종이 + 잉크) | 다크 (따뜻한 먹색 + 크림) |
|---|---|---|
| `background` · `surface` | `#f6f1e7` | `#16140f` |
| `on-background` · `on-surface` | `#211d17` | `#ece5d8` |
| `surface-container-lowest` | `#fffdf8` | `#0f0d0a` |
| `surface-container-low` | `#f0eadd` | `#1d1a15` |
| `surface-container` | `#e9e1d1` | `#25211b` |
| `surface-container-high` | `#e0d7c4` | `#2f2a23` |
| `surface-container-highest` | `#d6ccb6` | `#3a342c` |
| `on-surface-variant` | `#5a5243` | `#bfb6a4` |
| `outline` | `#7d7362` | `#8d8473` |
| `outline-variant` | `#cfc5b0` | `#4b453a` |
| `primary` (앰버) | `#9a4b05` | `#f0a53a` |
| `on-primary` | `#ffffff` | `#2b1900` |
| `primary-container` | `#f4c27c` | `#6b4208` |
| `on-primary-container` | `#3a2200` | `#ffdcae` |
| `secondary` (강청) | `#255f86` | `#7fb4de` |
| `on-secondary` | `#ffffff` | `#07263d` |
| `tertiary` (초록) | `#1c6a44` | `#6fcf9f` |
| `on-tertiary` | `#ffffff` | `#00311e` |
| `error` (산호 빨강) | `#b3261e` | `#ff8a7a` |
| `on-error` | `#ffffff` | `#4a0903` |
| `error-container` | `#f9dcd7` | `#7a1e14` |
| `on-error-container` | `#5c0f0a` | `#ffdad4` |

대비 (WCAG 2.1, 계산값): 다크 — 본문 14.7:1(배경), `on-surface-variant` 9.2:1, `primary` 8.9:1, `secondary` 8.3:1, `tertiary` 9.7:1, `error` 8.0:1, `outline` 5.0:1.
라이트 — 본문 14.9:1, `on-surface-variant` 6.9:1, `primary` 5.5:1, `secondary` 6.1:1, `tertiary` 5.8:1, `error` 5.8:1, `outline` 4.1:1. 가장 낮은 조합(라이트 `primary`가 `surface-container-high` 위에서 4.3:1)은
`high`·`highest` 위에 텍스트로 쓰지 않는다(AC-2는 `lowest`·`low`·`container`까지 4.5:1을 요구한다).

색 역할: `primary` 앰버 = VU 미터·진공관 불빛(주 동작·진행 중), `tertiary` 초록 = 치지직 계열 초록을 눌러 쓴 색(완료), `secondary` 강청 = 테이프 라벨 청색(해야 할 일), `error` = 유튜브 빨강 계열의 산호.
보라·인디고·시안·네온 그라데이션은 쓰지 않는다. 컴포넌트는 토큰 클래스만 쓴다(hex 금지).

## 로고 (`docs/design/logo.svg` = `frontend/public/logo.svg`)

- 타일: `#1d1a15`(둥근 사각 48×48, rx 12). 막대 5개와 점. 그라데이션 없음.
- 막대(`stroke`): `#f0a53a`. 점(`fill`): `#6fcf9f`. 사용할 수 있는 hex는 이 세 개뿐이다.
- 타일 경계는 `Logo` 컴포넌트의 `ring-outline`이 만든다(008).

## 문서 변경

- `docs/design/tokens-dark.md`·`tokens-light.md`: 머리말(`name`)을 "TrackSync Studio Dark"·"TrackSync Studio Light"로, `colors` 블록은 위 표의 24개 토큰으로 줄인다
  (쓰이지 않던 `*-fixed`·`surface-tint` 등은 지운다). `typography`·`rounded`·`spacing`은 그대로.
- DESIGN.md 11장 "디자인 시스템": 토큰 절의 이름·컨셉 문장 갱신, 와이어프레임 색은 기준이 아니라는 문장 추가.
- PRD FR-17: "다크/라이트 테마를 OS 설정에 맞춰, 스튜디오 팔레트로 보여준다".

## 내부 인터페이스
없음.
