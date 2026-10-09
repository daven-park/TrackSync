---
id: "NNN"
title: 기능 이름
status: Draft          # Draft | Ready | Planned | In Progress | Done | ML 보류
milestone: M1          # M1 수집 | M2 UI | M3 구간 분류 | M4 곡 인식
domains: [ING]         # IDN ING TRK EXP SEG REC UI
prd: [FR-00]
depends_on: []         # 먼저 Done이어야 하는 스펙 id
---

# NNN 기능 이름

## 배경
왜 필요한가. 지금 무엇이 안 되는가 (코드 위치 포함).

## 사용자 스토리
- (누구)로서 (무엇)을 하고 싶다. (왜)

## 요구사항
- R1. 한 문장, 검증 가능하게.

## 수용 기준
수용 기준 하나 = 테스트 하나 이상. 티어는 CONTRIBUTING.md 5.2 기준.

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given …, When …, Then … | R1 | unit |

## 계약
[contract.md](contract.md). 도메인 계약: [docs/contracts/domains/…](../../docs/contracts/domains/).

## 데이터 변경
없음 / [docs/erd.md](../../docs/erd.md)의 어느 테이블·컬럼 (ERD를 같은 커밋에서 고친다).

## 범위 밖
- 이 스펙에서 하지 않는 것.

## 미결 사항
없음. (하나라도 있으면 status는 Ready가 될 수 없다.)

## 검증 기록
spec-verify가 채운다: 날짜, 커밋 범위, `N passed`, 커버리지, 수용 기준별 결과.
