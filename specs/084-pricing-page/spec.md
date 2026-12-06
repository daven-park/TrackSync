---
id: "084"
title: 요금제 & 멤버십 페이지 (시안 _2) + 문의 폼
status: Done
milestone: Post-MVP
domains: [UI, IDN]
prd: [FR-22, FR-29, NFR-08, NFR-10]
depends_on: ["083"]
---

# 084 요금제 & 멤버십

## 배경
시안 `~/Downloads/tracksync_UI/_2`는 요금제 페이지다(히어로·월간/연간 전환·Free/Creator Pro/Studio 카드·기능 비교표·후기·FAQ·신뢰 카드·엔터프라이즈 문의).
083에서 사이드바·상단바가 `/pricing`을 가리키지만 페이지가 없다. 결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 084 — **가격 표시 + '출시 예정'**, 결제 버튼 없음, **문의 폼(DB 저장)**.

시안 요소 분류(NFR-10 — 실제 값·실제 정책만):
- **넣는다**: 히어로, 월간/연간 전환(연간 20% 할인: ₩19,000 → 연 ₩182,400 = 월 ₩15,200), 플랜 카드 3개(Free = 지금 쓰는 플랜, Pro·Studio = 출시 예정), 실제 기능 비교표, FAQ(실제 동작), 신뢰 카드 3개(실제 정책), 문의 폼.
- **바꾼다**: 플랜 설명·기능은 지금 있는 기능과 076 분석 모델 카드의 Pro 설명만. 출시 전이라 정해지지 않은 한도는 "출시 때 안내".
- **뺀다**: 정확도 %(88.4·99.2·99.9), 처리 속도("3.8분"·"28분"·"4배속"), "90% 단축", "4K/FLAC/320kbps", MR 분리, 후기·별점, "가장 인기", "7일 무료 체험", "30일 환불 보장", "256비트 결제", 결제 수단 FAQ·구독 취소 FAQ(결제 없음), "1,200+ 크리에이터", "월 3회"·"1시간" 같은 지어낸 한도, REST API·웹훅·전담 엔지니어 등 없는 기능.
- 엔터프라이즈 문의는 같은 문의 폼. 운영자 메일 알림은 메일 모듈이 생기는 085에서 붙인다(이 스펙은 저장까지).

## 사용자 스토리
- 스트리머로서 지금 무엇을 무료로 쓰는지, Pro가 무엇을 더 주는지, 얼마가 될지 알고 싶다.
- 팀·MCN 담당자로서 Studio 플랜을 문의하고 싶다.

## 요구사항
- R1. **문의 API.** `POST /inquiries`는 로그인 없이 이름(1~50자)·이메일(형식)·문의 종류(`studio`·`enterprise`·`other`)·내용(1~2000자)을 받아 저장하고 201 `{id}`. 형식이 틀리면 422. (FR-29)
- R2. **플랜 데이터.** 프런트 `PLANS`가 세 플랜의 이름·월 가격·설명·기능·상태(`current`·`coming`)를 갖고, `yearlyMonthly(price)` = `round(price × 0.8 / 100) × 100`, `yearlyTotal(price)` = `price × 12 × 0.8`. (FR-29)
- R3. **플랜 카드.** 월간/연간 전환(`radiogroup` "결제 주기")에 따라 가격이 "₩19,000 / 월" ↔ "₩15,200 / 월 · 연 ₩182,400"으로 바뀐다. Free는 "지금 쓰는 플랜", Pro는 "추천"·"출시 예정"(비활성 버튼), Studio는 "출시 예정"과 "문의하기"(문의 폼으로 이동). (FR-22, FR-29, NFR-10)
- R4. **비교표.** 행: 곡 인식 모델, 분석할 수 있는 파일, 댓글 형식·내보내기, 공유 링크, 감지 구간·음량 파형, 실시간 스트림 모니터. 정해지지 않은 칸은 "출시 때 안내". (FR-29, NFR-10)
- R5. **FAQ·신뢰 카드.** FAQ 4개(긴 방송, 토크가 섞인 방송, 결제 시기, 원본 오디오 보관)와 신뢰 카드 3개(원본 오디오는 처리 뒤 삭제, 결제 정보를 받지 않음, Pro 출시 전 모든 기능 무료). 내용은 contract.md 그대로. (FR-29, NFR-10)
- R6. **문의 폼.** 이름·이메일·문의 종류·내용, 보내면 "문의를 보냈어요. 남겨 주신 이메일로 답할게요", 실패면 "문의를 보내지 못했어요. 잠시 뒤 다시 시도해 주세요", 422면 그 칸 아래 안내. 보내는 동안 버튼 비활성. (FR-29)
- R7. **페이지.** `/pricing`은 위 순서(히어로 → 결제 주기 → 카드 → 비교표 → FAQ → 신뢰 카드 → 문의)이고 셸 안에 있다. 사이드바 "요금제 & 멤버십"이 현재 페이지. (FR-29)
- R8. **회귀.** 기존 화면·이름은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 올바른 본문, When `POST /inquiries`(쿠키 없음), Then 201 `{id}`이고 행이 저장된다; 이름 빈칸·51자, 이메일 `abc`, 종류 `x`, 내용 2001자 각각 422 | R1 | integration |
| AC-2 | Given `PLANS`, Then 순서 free·pro·studio, 가격 0·19000·49000, 상태 current·coming·coming; `yearlyMonthly(19000)` = 15200, `yearlyTotal(19000)` = 182400, `yearlyMonthly(0)` = 0 | R2 | unit |
| AC-3 | Given 플랜 카드, Then "월간"이 선택돼 Pro에 "₩19,000"·"/ 월", When "연간 (20% 할인)"을 고르면 "₩15,200"과 "연 ₩182,400"; Free 카드에 "지금 쓰는 플랜", Pro에 "추천"·비활성 "출시 예정", Studio의 "문의하기"가 `#contact` 링크 | R3 | unit |
| AC-4 | Given 비교표, Then 열 머리 Free·Creator Pro·Studio, 행 6개의 이름과 contract.md 칸 값(정해지지 않은 칸 "출시 때 안내") | R4 | unit |
| AC-5 | Given FAQ, Then 질문 4개가 `details`로 접혀 있고 열면 답이 보이며; 신뢰 카드 3개의 제목이 보인다 | R5 | unit |
| AC-6 | Given 문의 폼, When 칸을 채워 보내면, Then `submitInquiry`가 그 값으로 불리고 성공 문구가 보이며 칸이 비워진다; 실패면 실패 문구, 422(이메일)면 이메일 칸 아래 안내 | R6 | unit |
| AC-7 | Given `submitInquiry`, Then 201 → `ok`, 422 → `invalid`(서버 오류의 첫 칸 이름 `field`), 그 밖·예외 → `failed`; 쿠키를 보내지 않는다 | R6 | unit |
| AC-8 | Given 실제 프런트·백엔드, When `/pricing`에서 "연간 (20% 할인)"을 고르고 문의 폼을 보내면, Then 가격이 "₩15,200"으로 바뀌고 성공 문구가 보이며, 사이드바 "요금제 & 멤버십"이 현재 페이지다 | R1, R3, R6, R7 | e2e |
| AC-9 | Given 기존 pytest·Playwright 전체, Then 통과한다 | R8 | e2e |
| AC-10 | Given 갱신된 문서, Then PRD FR-29, ERD `inquiries`, 계약 색인, DESIGN.md 11장 "요금제 & 멤버십" 행이 이 스펙과 같다 | R1~R7 | 문서 (spec-verify에서 확인) |
| AC-11 | Given `/pricing`을 라이트·다크 × 1440·375px로 봄, Then 시안 `_2`의 순서(히어로·전환·카드 3개·비교표·FAQ·신뢰·문의)이고 375px에서 카드가 한 열, 비교표는 가로 스크롤(문서는 넘치지 않음) | R3~R7 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
새 테이블 `inquiries` — [docs/erd.md](../../docs/erd.md)를 같은 커밋에서 고친다.

## 범위 밖
- 결제(Stripe)·구독·해지, 무료 체험, 문의 관리 화면·답장 기능, 운영자 메일 알림(085), 스팸 방지(운영 스펙), 시안의 "뺀다" 목록 전부.

## 미결 사항
없음. 결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 084. Claude 기본값: 연간 가격은 월 가격 × 0.8을 100원 단위 반올림, 문의 종류 3개.

## 검증 기록
- 날짜: 2026-12-05. 커밋 범위: `941f9e8..HEAD` (Codex 구현 커밋 10개 `4f995ef`~`fb7dd06` + Claude 문서 커밋). Codex STOPPED 1회 — T8: 계약의 h1 `<br />` 앞 공백 누락으로 접근 가능한 이름이 붙음 → `{" "}` 추가(`dcbc2d6`).
- 백엔드: ruff·format(651 files)·mypy(82 files) 통과, unit `839 passed`, integration `244 passed`, 전체 `1077 passed, 8 deselected`,
  `TOTAL 3692 0 738 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`; `api/routers/inquiries.py 14 0 0 0 100%`), e2e `8 passed`.
- 프런트엔드(T10 뒤): lint·typecheck 통과, vitest `61 files, 355 passed`, 구문 986/986·분기 914/914·함수 305/305·라인 855/855(100%), build 통과(`○ /pricing`), Playwright `39 passed`(기존 38 + pricing 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | tests/test_inquiries.py 두 테스트 | 통과 |
| AC-2 | lib/plans.test.ts | 통과 |
| AC-3 | pricing-plans.test.tsx | 통과 |
| AC-4 | pricing-comparison.test.tsx | 통과 |
| AC-5 | pricing-faq.test.tsx | 통과 |
| AC-6 | inquiry-form.test.tsx | 통과 |
| AC-7 | lib/inquiry.test.ts | 통과 |
| AC-8 | e2e/pricing.spec.ts | 통과(확인 테스트, 가드: 기대 가격 ₩15,300 → 1 failed) |
| AC-9 | pytest·Playwright 전체 | 통과 |
| AC-10 | PRD FR-29, ERD `inquiries`, 계약 색인, DESIGN.md "요금제 & 멤버십" 행 | 일치(`c54647b`; 색인 상태는 아래에서 "구현됨"으로) |
| AC-11 | 스크린샷 대조 | 통과(T10 뒤) |

- 계약 대조: 문의 API(인증 없음·검사·422 칸 이름), 플랜·가격 계산(연 ₩182,400·월 ₩15,200), 비교표·FAQ·신뢰 카드 문구 일치. 새 의존성 없음(정규식 이메일 검사). 시안의 지어낸 수치·약속은 화면에 없음.
  diff에 `Any`·`any`·`# type: ignore`·`@ts-ignore`·hex 색 없음. `agent_scope --range` 전 구간 통과.
- 설계 대조 점검에서 고친 것: "연간 (20% 할인)" 세 줄 접힘, Free 라벨 중복, 카드 제목 높이 어긋남(T10).
- 화면 확인: `/pricing` 라이트·다크 × 1440·375px — 가로 넘침 0px, 콘솔 오류 0. 375px 카드 한 열, 비교표만 표 안 가로 스크롤. 임시 스크립트는 지웠다.
- 확인 못 함: 운영자 메일 알림(085에서), 스팸·대량 문의 대응(범위 밖), Safari·Firefox의 `details` 모양.
