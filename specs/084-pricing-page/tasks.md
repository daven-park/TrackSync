# 084 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-29, ERD `inquiries`, 계약 색인, DESIGN.md)는 스펙 정의 커밋에서 갱신했다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(커버리지 100%). 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22).
- 새 의존성 금지(이메일 검사는 정규식). 백엔드 테스트는 `TestClient`와 기존 테스트 DB 픽스처(`tests/test_job_list.py`의 `authed_client`에서 쿠키를 지워 쓰면 된다).
- 값·문구·클래스·표 값은 [contract.md](contract.md)에서 **그대로 복사**. 프런트 응답은 가드로(`as` 없음).

## 기존 테스트 변경
없음(새 페이지·새 컴포넌트만). 083의 사이드바 `/pricing` 링크는 그대로.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T4 |
| AC-4 | T5 |
| AC-5 | T6 |
| AC-6 | T7 |
| AC-7 | T3 |
| AC-8 | T9 |
| AC-9 | T9 (VERIFY와 spec-verify) |
| AC-10 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-11 | T8, T10, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 로그인 없이 문의를 저장한다
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_inquiries.py (새 파일. `test_create_inquiry_without_login`: 201 `{id}`, 행 값(이름·이메일 앞뒤 공백 제거); `test_inquiry_validation_rejects_bad_fields`: AC-1의 다섯 경우 각각 422이고 `detail[0]["loc"][-1]`이 칸 이름)
- 수정 파일: src/setlister/db/models.py, src/setlister/api/schemas.py, src/setlister/api/routers/inquiries.py, src/setlister/api/main.py
- 메모: 계약 "API"·"데이터". `pytestmark = pytest.mark.integration`.
- 커밋: feat(api): store pricing inquiries
- [x] RED (문의 경로 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (4f995ef)

### T2 플랜 데이터와 연간 가격을 계산한다
- 담당: Codex
- AC: AC-2
- 테스트: unit — frontend/src/lib/plans.test.ts (새 파일. AC-2, `formatWon(19000)` === "₩19,000", `PLANS`의 문구가 계약과 같다)
- 수정 파일: frontend/src/lib/plans.ts
- 메모: 계약 "`lib/plans.ts`".
- 커밋: feat(ui): define plans and yearly prices
- [x] RED (plans 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (29796c7)

### T3 프런트가 문의를 보낸다
- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/lib/inquiry.test.ts (새 파일. 201 → ok, 422 `{detail:[{loc:["body","email"]}]}` → invalid email, 422 모양 다름 → invalid "", 500·예외 → failed, 요청 옵션에 `credentials` 없음·JSON 본문)
- 수정 파일: frontend/src/lib/inquiry.ts
- 메모: 계약 "`lib/inquiry.ts`".
- 커밋: feat(ui): submit inquiries
- [x] RED (inquiry lib 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (a4055fb)

### T4 플랜 카드가 결제 주기에 따라 가격을 바꾼다
- 담당: Codex
- AC: AC-3
- 테스트: unit — frontend/src/components/pricing-plans.test.tsx (새 파일. AC-3 — `getByRole("radiogroup", { name: "결제 주기" })`, `article` 이름별 확인, Pro 버튼 비활성, Studio 링크 `href="#contact"`, 기능 줄 앞 아이콘)
- 수정 파일: frontend/src/components/pricing-plans.tsx
- 메모: 계약 "`PricingPlans`". 아이콘 `Check`. Pro 카드 테두리는 CARD 문자열 치환(078 재생 중 카드와 같은 이유).
- 커밋: feat(ui): add pricing plan cards
- [x] RED (카드 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (d139e00)

### T5 기능 비교표가 실제 값만 보인다
- 담당: Codex
- AC: AC-4
- 테스트: unit — frontend/src/components/pricing-comparison.test.tsx (새 파일. 표의 열 머리·행 머리(`rowheader`)·칸 값이 계약 표와 같다, 감싸개 `overflow-x-auto`)
- 수정 파일: frontend/src/components/pricing-comparison.tsx
- 메모: 계약 "`PricingComparison`".
- 커밋: feat(ui): add the plan comparison table
- [x] RED (비교표 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (4887a5e)

### T6 FAQ와 신뢰 카드가 실제 정책을 보인다
- 담당: Codex
- AC: AC-5
- 테스트: unit — frontend/src/components/pricing-faq.test.tsx (새 파일. 질문 4개 `summary`·접힘(`open` 아님)·클릭 뒤 답 보임, 신뢰 카드 제목 3개·아이콘)
- 수정 파일: frontend/src/components/pricing-faq.tsx
- 메모: 계약 "`PricingFaq`" 두 표. 아이콘 `Trash2`·`CreditCard`·`Gift`.
- 커밋: feat(ui): add the pricing FAQ and trust notes
- [x] RED (FAQ 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3c9b880)

### T7 문의 폼이 보내고 결과를 알려 준다
- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/components/inquiry-form.test.tsx (새 파일. `vi.mock("@/lib/inquiry", …)`. 성공 → 인자·성공 문구·칸 비움, 보내는 동안 버튼 비활성, 실패 → 실패 문구, invalid email → 이메일 칸 아래 안내; `section`의 `id="contact"`)
- 수정 파일: frontend/src/components/inquiry-form.tsx
- 메모: 계약 "`InquiryForm`".
- 커밋: feat(ui): add the inquiry form
- [x] RED (폼 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ec98b14)

### T8 요금제 페이지가 모든 부분을 순서대로 놓는다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/app/pricing/page.test.tsx (새 파일. `h1` 이름 "라이브 노래방송을 위한 TrackSync 요금제", 영역 순서 "요금제" → "기능 비교" → "자주 묻는 질문" → "문의하기", `main`이 `max-w-6xl`; 자식 컴포넌트의 fetch는 없다)
- 수정 파일: frontend/src/app/pricing/page.tsx
- 메모: 계약 "페이지". `metadata` 포함.
- 커밋: feat(ui): add the pricing page
- [x] RED (페이지 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (17ac415)

### T9 실제 서버로 연간 가격을 보고 문의를 보낸다
- 담당: Codex
- AC: AC-8, AC-9
- 테스트: e2e — frontend/e2e/pricing.spec.ts (새 파일. 사이드바 "요금제 & 멤버십" 클릭 → `/pricing`, 그 링크 `aria-current="page"`, "연간 (20% 할인)" 선택 → Creator Pro 카드에 "₩15,200", 문의 폼 채워 "문의 보내기" → 성공 문구)
- 수정 파일: frontend/e2e/pricing.spec.ts
  - 유형: 확인 테스트 — T1~T8 뒤 처음부터 통과한다. 가드 확인: 기대 가격을 "₩15,300"으로 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`, 백엔드 `uv run pytest`. 포트가 쓰이고 있으면 STOPPED.
- 커밋: test(e2e): view yearly prices and send an inquiry
- [x] RED N/A (확인 테스트, 가드: 기대 가격 ₩15,300 → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ad7eb16)

### T10 fix: 결제 주기 글자가 한 줄이고 Free 라벨이 겹치지 않으며 카드 제목이 나란하다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/components/pricing-plans.test.tsx (두 라벨이 `whitespace-nowrap`·`px-4`, 각 카드 머리 줄이 `min-h-6`, Free 카드에 "기본 플랜" 라벨과 아래 "지금 쓰는 플랜" 표시가 각각 하나), frontend/src/lib/plans.test.ts (Free `tier`가 "기본 플랜")
- 수정 파일: frontend/src/components/pricing-plans.tsx, frontend/src/lib/plans.ts
- 메모: 계약 "`lib/plans.ts`" Free 줄과 "`PricingPlans`" 결제 주기·머리 줄(2026-12-05 설계 대조 점검). 기존 테스트 변경: 같은 스펙 T2·T4가 Free `tier` "지금 쓰는 플랜"을 고정했다면 "기본 플랜"으로 바꾸고, "지금 쓰는 플랜" 글자를 `getAllByText`로 세던 곳은 하나로 바꾼다. e2e `pricing.spec.ts`는 이 글자를 쓰지 않는다.
- 커밋: fix(ui): tidy the pricing cycle toggle and plan headers
- [x] RED (줄바꿈·라벨 중복·머리 높이)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (fb7dd06)
