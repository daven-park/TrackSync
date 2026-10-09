---
id: "008"
title: 로그인 화면
status: Planned
milestone: M2
domains: [IDN, UI]
prd: [FR-01]
depends_on: ["006", "007"]
---

# 008 로그인 화면

## 배경
지금 `/login`은 "계정" 제목과 로그인 링크·로그아웃 버튼만 있는 임시 화면이다. 와이어프레임
([login-dark.png](../../docs/design/wireframes/login-dark.png))은 좌측 소개 패널 + 우측 로그인 카드다.
로그아웃은 006에서 상단바로 옮겼다.

## 사용자 스토리
- 처음 온 사용자로서 이 서비스가 무엇을 해주는지 보고, Google 계정으로 바로 시작하고 싶다.

## 요구사항
- R1. 좌측 소개 패널(로고, 한 줄 소개, 핵심 가치 설명)과 우측 로그인 카드("TrackSync 시작하기" + Google 버튼).
- R2. Google 버튼은 백엔드 `/auth/google/login`으로 이동한다.
- R3. 이미 로그인 상태면 홈(`/`)으로 바로 보낸다.
- R4. 로그인 상태를 확인하는 동안 확인 중 문구를 보여준다.
- R5. 이메일·비밀번호 입력, 회원가입 탭, 통계 수치, 후기는 없다 ([DESIGN.md 11장](../../DESIGN.md#화면별-범위)).

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 비로그인(401), Then "Google 계정으로 계속하기" 링크가 `${API}/auth/google/login`을 가리킨다 | R1, R2 | unit |
| AC-2 | Given 로그인 상태(200), Then `router.replace("/")`가 호출되고 로그인 버튼은 없다 | R3 | unit |
| AC-3 | Given `/auth/me` 응답 전, Then "로그인 상태를 확인하고 있어요"가 보인다 | R4 | unit |
| AC-4 | Given 비로그인, Then 화면에 텍스트 입력 칸이 하나도 없다 | R5 | unit |
| AC-5 | Given 로그아웃 상태 브라우저, When `/login` 방문, Then Google 버튼이 보인다 | R1 | e2e |
| AC-6 | Given 로그인 상태 브라우저, When `/login` 방문, Then 주소가 `/`가 된다 | R3 | e2e |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음.

## 범위 밖
- 이용약관·개인정보처리방침 (공개 출시 전 별도 스펙)
- OAuth 실패(502) 안내 화면 — 백엔드 응답 그대로

## 미결 사항
없음.

## 검증 기록
