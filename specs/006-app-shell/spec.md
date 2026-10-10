---
id: "006"
title: 앱 셸 (디자인 토큰·폰트·사이드바·상단바·로그아웃)
status: In Progress
milestone: M2
domains: [UI, IDN]
prd: [FR-01, FR-17]
depends_on: []
---

# 006 앱 셸

## 배경
프론트엔드는 create-next-app 기본 스타일과 임시 내비(`Nav`: 카탈로그·계정 링크)뿐이다. 와이어프레임의 공통 셸
(사이드바·상단바)과 디자인 토큰(다크/라이트)이 모든 화면의 전제다. 로그아웃은 지금 로그인 화면에만 있다.

## 사용자 스토리
- 사용자로서 어느 화면에서든 업로드 화면과 결과 화면 사이를 오가고, 누구로 로그인했는지 보고, 로그아웃하고 싶다.
- 밤에 방송을 정리하는 사용자로서 OS 다크 모드를 쓰면 화면도 어둡길 원한다.

## 요구사항
- R1. 색 토큰을 `globals.css`에 CSS 변수로 정의하고, 라이트가 기본·`prefers-color-scheme: dark`에서 같은 이름을
  다크 값으로 바꾼다. Tailwind 테마(`--color-*`)에 연결한다.
- R2. 본문 Plus Jakarta Sans, 수치·시각 JetBrains Mono를 `next/font/google`로 불러온다. 한글은 시스템 폰트로 대체.
- R3. 사이드바: TrackSync 로고 + "업로드 & 분석"(`/`) + "분석 결과" 메뉴, 현재 위치 표시.
- R4. 상단바: 로그인 상태면 이메일과 로그아웃 버튼, 아니면 로그인 링크.
- R5. 로그아웃하면 세션을 지우고 로그인 화면으로 간다.
- R6. 768px 미만에선 사이드바가 상단 가로 메뉴가 되고 가로 스크롤이 생기지 않는다.
- R7. 문서 언어 `ko`, 제목 `TrackSync`.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `globals.css`, Then 라이트 블록과 다크 블록이 같은 `--color-*` 이름 집합을 정의하고, 그 집합은 contract의 필수 토큰을 모두 포함한다 | R1 | unit |
| AC-2 | Given 폰트 모듈, Then Plus Jakarta Sans·JetBrains Mono 변수 클래스를 함께 내보낸다 | R2 | unit |
| AC-3 | Given 경로 `/`, When 사이드바 렌더, Then 로고(alt "TrackSync")와 "업로드 & 분석"이 `aria-current="page"`인 `/` 링크로 보인다 | R3 | unit |
| AC-4 | Given 경로 `/jobs/12`, Then "분석 결과"가 현재 위치로 표시되고, 경로 `/`에선 "분석 결과"가 비활성(`aria-disabled`)이다 | R3 | unit |
| AC-5 | Given `/auth/me`가 200, When 상단바 렌더, Then 이메일과 "로그아웃" 버튼이 보인다 | R4 | unit |
| AC-6 | Given `/auth/me`가 401, Then "로그인" 링크(`/login`)가 보인다 | R4 | unit |
| AC-7 | When "로그아웃" 클릭, Then `POST /auth/logout`(credentials include)을 부르고 `/login`으로 이동한다 | R5 | unit |
| AC-8 | Given 레이아웃 메타데이터, Then 제목은 `TrackSync`다 | R7 | unit |
| AC-9 | Given 375px 화면, When `/`를 열면, Then 메뉴가 보이고 가로 스크롤이 없다 | R6 | e2e |

## 계약
[contract.md](contract.md). 디자인 규칙: [DESIGN.md 11장](../../DESIGN.md#11-ui-설계).

## 데이터 변경
없음.

## 범위 밖
- 아바타·플랜 이름·알림·AI 할당량·PRO 업그레이드 (Post-MVP, [wireframe-analysis.md](../../docs/wireframe-analysis.md) W-02~W-09)
- 수동 테마 전환 버튼

## 미결 사항
없음.

## 검증 기록
