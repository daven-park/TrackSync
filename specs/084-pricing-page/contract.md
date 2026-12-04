# 084 계약 — 요금제 & 멤버십

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙.
**배치 규칙**: 본문 `max-w-6xl`. 카드 격자 `grid gap-6 lg:grid-cols-3`(375px 한 열), 각 카드 `flex flex-col`이고 버튼은 `mt-auto`로 카드 아래 정렬. 비교표 감싸개 `overflow-x-auto`(표 `min-w-[40rem]`). 문의 폼은 `max-w-2xl`.

## API — `POST /inquiries` (`src/setlister/api/routers/inquiries.py`, 새)
- 인증 없음. 요청
  ```json
  { "name": "김스트리머", "email": "me@example.com", "kind": "studio", "message": "MCN 소속 채널 5개입니다." }
  ```
  스키마 `InquiryIn`: `name: str`(앞뒤 공백 제거 후 1~50자), `email: str`(정규식 `^[^@\s]+@[^@\s]+\.[^@\s]+$`, 254자 이하), `kind: InquiryKind`, `message: str`(앞뒤 공백 제거 후 1~2000자).
  pydantic `Field`·`field_validator`로 검사 → 실패는 FastAPI 422 기본 본문(`detail` 배열, 각 `loc` 마지막이 칸 이름).
- 201 `{"id": 7}`(`InquiryCreatedOut`).
- 새 의존성 없음(이메일 검사는 정규식 — `email-validator` 패키지를 들이지 않는다).

## 데이터 (`src/setlister/db/models.py`)

```python
class InquiryKind(StrEnum):
    STUDIO = "studio"
    ENTERPRISE = "enterprise"
    OTHER = "other"


class InquiryRecord(Base):
    """A pricing-page inquiry (specs/084). Stored only; mail notice comes with specs/085."""

    __tablename__ = "inquiries"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str]
    kind: Mapped[InquiryKind] = mapped_column(_str_enum(InquiryKind))
    message: Mapped[str]
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

## 프런트 `lib/plans.ts` (새)

```ts
export type PlanId = "free" | "pro" | "studio";
export type Plan = { id: PlanId; name: string; tier: string; price: number; description: string; features: string[]; status: "current" | "coming" };
export const PLANS: Plan[] = [
  { id: "free", name: "Free", tier: "기본 플랜", price: 0, status: "current",
    description: "TrackSync가 학습한 표준 모델로 노래방송 다시보기의 타임라인을 정리해요.",
    features: ["YouTube 링크·파일 분석 (파일 500MB 이하)", "노래 구간 자동 감지 (표준 모델)", "트랙 편집·직접 추가", "댓글 형식 4종 복사 · TXT/CSV 내려받기", "공유 링크", "감지 구간·음량 파형", "실시간 스트림 모니터 (동시 1개 · 최대 8시간)"] },
  { id: "pro", name: "Creator Pro", tier: "추천", price: 19000, status: "coming",
    description: "더 정밀하게 튜닝한 곡 인식 모델로 분석해요.",
    features: ["Free의 모든 기능", "튜닝한 상위 곡 인식 모델", "고도화 서비스 우선 제공"] },
  { id: "studio", name: "Studio / Agency", tier: "팀·MCN", price: 49000, status: "coming",
    description: "여러 채널을 함께 운영하는 팀을 위한 플랜이에요. 구성은 문의로 안내해요.",
    features: ["Creator Pro의 모든 기능", "팀·여러 채널 운영 상담"] },
];
export function yearlyMonthly(price: number): number   // Math.round(price * 0.8 / 100) * 100
export function yearlyTotal(price: number): number     // price * 12 * 0.8 (정수)
export function formatWon(value: number): string       // "₩19,000" (toLocaleString("ko-KR"))
```

## 프런트 `lib/inquiry.ts` (새)

```ts
export type InquiryKind = "studio" | "enterprise" | "other";
export type InquiryInput = { name: string; email: string; kind: InquiryKind; message: string };
export type InquiryResult = { kind: "ok" } | { kind: "invalid"; field: string } | { kind: "failed" };
export function submitInquiry(input: InquiryInput): Promise<InquiryResult>
```
`POST ${API_URL}/inquiries`, `Content-Type: application/json`, `credentials` 없음. 201 → ok. 422 → 본문 `detail[0].loc`의 마지막 문자열을 `field`로(모양이 다르면 `field: ""`). 그 밖·예외 → failed.

## 컴포넌트

### `PricingPlans` (`components/pricing-plans.tsx`, 새, client)
```
section aria-label="요금제"  flex flex-col gap-6
├─ div role="radiogroup" aria-label="결제 주기"  self-center inline-flex gap-1 rounded-lg bg-surface-container p-1
│     label 두 개(라디오 sr-only + 글자, 선택 = 포인트 채움 — 077 탭과 같은 클래스 + `whitespace-nowrap px-4`): "월간" / "연간 (20% 할인)"
└─ div grid gap-6 lg:grid-cols-3
     article 마다 aria-label={plan.name}  {CARD} flex flex-col gap-4 p-6  (pro는 CARD 대신 border-secondary 테두리 문자열 치환 + ring-1 ring-secondary)
       ├─ div flex min-h-6 items-center justify-between: p text-xs font-semibold tracking-wide text-on-surface-variant {plan.tier} + (coming) 배지 "출시 예정"(rounded-full border border-outline-variant px-2 py-0.5 text-xs font-semibold text-on-surface-variant)
       ├─ h3 text-xl font-bold text-on-surface {plan.name}
       ├─ p text-sm text-on-surface-variant {plan.description}
       ├─ 가격: p flex items-baseline gap-1: span text-4xl font-bold tabular-nums text-on-surface {formatWon(월간 ? price : yearlyMonthly(price))} + span text-sm text-on-surface-variant "/ 월"
       │        (연간이고 price > 0) p text-sm text-on-surface-variant "연 {formatWon(yearlyTotal(price))}"
       ├─ ul flex flex-col gap-2 text-sm: li flex items-start gap-2  <Check className="mt-0.5 size-4 shrink-0 text-secondary"/> <span>{feature}</span>
       └─ div mt-auto:
            free  → p (버튼이 아닌 표시) rounded-lg border border-outline-variant px-4 py-2 text-center text-sm font-semibold text-on-surface-variant "지금 쓰는 플랜"
            pro   → button type="button" disabled className={`${BUTTON_PRIMARY} w-full`} "출시 예정"
            studio→ a href="#contact" className={`${BUTTON_OUTLINE} w-full`} "문의하기"
```

### `PricingComparison` (`components/pricing-comparison.tsx`, 새)
```
section aria-label="기능 비교"  flex flex-col gap-4
├─ h2 text-2xl font-bold text-on-surface "기능 비교"
└─ div overflow-x-auto {CARD}
     table min-w-[40rem] w-full text-sm
       thead: th(scope col) "기능" · "Free" · "Creator Pro" · "Studio"
       tbody tr 마다: th scope="row" + td 3개
```
| 기능 | Free | Creator Pro | Studio |
|---|---|---|---|
| 곡 인식 모델 | 표준 모델 | 튜닝한 상위 모델 | 튜닝한 상위 모델 |
| 분석할 수 있는 파일 | YouTube 링크 · 파일 500MB 이하 | 출시 때 안내 | 출시 때 안내 |
| 댓글 형식·내보내기 | 4종 · TXT/CSV | 4종 · TXT/CSV | 4종 · TXT/CSV |
| 공유 링크 | 지원 | 지원 | 지원 |
| 감지 구간·음량 파형 | 지원 | 지원 | 지원 |
| 실시간 스트림 모니터 | 동시 1개 · 최대 8시간 | 출시 때 안내 | 출시 때 안내 |

### `PricingFaq` (`components/pricing-faq.tsx`, 새)
```
section aria-label="자주 묻는 질문"  flex flex-col gap-4
├─ h2 "자주 묻는 질문"
├─ div flex flex-col gap-3: details 마다 {CARD} p-4  > summary cursor-pointer font-semibold text-on-surface {FOCUS} rounded-sm {질문}  + p mt-3 text-sm text-on-surface-variant {답}
└─ div grid gap-4 md:grid-cols-3: 신뢰 카드 article {CARD} p-5: 아이콘(size-5 text-secondary) + h3 font-semibold + p text-sm text-on-surface-variant
```
| 질문 | 답 |
|---|---|
| 긴 방송(4시간 이상)도 분석되나요? | 네. YouTube 링크나 500MB 이하 파일이면 길이와 상관없이 10분 단위로 나눠 분석하고 하나의 타임라인으로 합쳐요. 걸리는 시간은 방송 길이에 따라 달라져요. |
| 토크나 잡담이 길게 섞여 있어도 곡을 찾나요? | 구간 분류 모델이 노래·허밍·대화·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요. 곡명은 결과 화면에서 확인하고 채우면 돼요. |
| 결제는 언제부터 하나요? | 아직 결제를 받지 않아요. Creator Pro는 튜닝한 곡 인식 모델이 준비되면 출시하고, 그 전까지 지금의 모든 기능은 무료예요. |
| 올린 영상의 원본 오디오를 보관하나요? | 아니요. 분석이 끝나면 원본 오디오를 지우고, 결과 화면 파형을 그리기 위한 1초 단위 음량 숫자만 남겨요. |

| 신뢰 카드 아이콘 | 제목 | 설명 |
|---|---|---|
| `Trash2` | 원본 오디오는 분석 뒤 삭제 | 타임라인과 1초 단위 음량만 남기고 오디오 파일은 지워요. |
| `CreditCard` | 결제 정보를 받지 않아요 | Pro 출시 전에는 카드 정보를 입력할 곳이 없어요. |
| `Gift` | 출시 전까지 모든 기능 무료 | 지금 있는 기능은 모두 Free 플랜에서 쓸 수 있어요. |

### `InquiryForm` (`components/inquiry-form.tsx`, 새, client)
```
section id="contact" aria-label="문의하기"  {CARD} mx-auto flex w-full max-w-2xl flex-col gap-4 p-6
├─ h2 "문의하기" + p text-sm text-on-surface-variant "Studio·엔터프라이즈 구성이나 궁금한 점을 남겨 주세요."
└─ form aria-label="문의 보내기" onSubmit  grid gap-4
     label "이름" + input(INPUT, required, maxLength 50)
     label "이메일" + input type="email"(INPUT, required)
     label "문의 종류" + select(같은 클래스 077 형식 선택): studio "Studio 플랜" / enterprise "기업·엔터프라이즈" / other "기타"
     label "문의 내용" + textarea(INPUT 클래스에서 h-10을 min-h-32 py-2로 바꾼 문자열, required, maxLength 2000)
     (invalid) 해당 칸 아래 p role="alert" text-sm text-error: name "이름을 1~50자로 적어 주세요" / email "이메일 형식을 확인해 주세요" / message "문의 내용을 1~2000자로 적어 주세요" / 그 밖 "입력값을 확인해 주세요"
     button type="submit" BUTTON_PRIMARY disabled={sending} "문의 보내기"
     (ok) p role="status" text-sm text-tertiary "문의를 보냈어요. 남겨 주신 이메일로 답할게요"  — 칸을 비운다
     (failed) p role="alert" text-sm text-error "문의를 보내지 못했어요. 잠시 뒤 다시 시도해 주세요"
```

### 페이지 `app/pricing/page.tsx` (새, 서버 컴포넌트)
```tsx
export const metadata: Metadata = { title: "요금제 & 멤버십 · TrackSync" };
export default function PricingPage() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-12 p-4 break-keep md:p-8">
      <header className="flex flex-col items-center gap-3 text-center">
        <p className="rounded-full border border-outline-variant px-3 py-1 text-xs font-semibold text-on-surface-variant">요금제 & 멤버십</p>
        <h1 className="text-3xl font-bold tracking-tight text-on-surface md:text-5xl">라이브 노래방송을 위한{" "}<br /><span className="text-secondary">TrackSync 요금제</span></h1>
        <p className="max-w-2xl text-on-surface-variant">지금은 모든 기능을 무료로 쓸 수 있어요. Creator Pro와 Studio는 출시를 준비하고 있어요.</p>
      </header>
      <PricingPlans /> <PricingComparison /> <PricingFaq /> <InquiryForm />
    </main>
  );
}
```
(동기 서버 컴포넌트라 단위 테스트로 그릴 수 있다 — `app/pricing/page.test.tsx`. `<br />` 앞 `{" "}`는 접근 가능한 이름이 "…위한 TrackSync…"로 띄어지게 한다 — 076 홈 히어로와 같은 방식.)

## 문서 갱신 (스펙 정의 커밋에서 Claude가)
PRD FR-29, ERD `inquiries`, 계약 색인 `POST /inquiries`, DESIGN.md 11장 "요금제 & 멤버십" 행.

## 사용자 문구
위 표·트리의 문구를 그대로 복사한다(히어로·플랜·비교표·FAQ·신뢰 카드·문의 폼). 그 밖에: "결제 주기"(radiogroup 이름), "월간", "연간 (20% 할인)", "/ 월", "연 {금액}", "출시 예정", "지금 쓰는 플랜", "문의하기", "기능 비교", "자주 묻는 질문".

## 내부 인터페이스
- `InquiryKind`·`InquiryRecord`(`db/models.py`), `InquiryIn`·`InquiryCreatedOut`(`api/schemas.py`), `api/routers/inquiries.py`.
- `lib/plans.ts`(`PLANS`·`yearlyMonthly`·`yearlyTotal`·`formatWon`), `lib/inquiry.ts`, `PricingPlans`·`PricingComparison`·`PricingFaq`·`InquiryForm`, `app/pricing/page.tsx`.

(2026-12-05 설계 대조 점검 보완: "연간 (20% 할인)"이 세 줄로 접혔고, Free 카드 위 라벨과 아래 표시가 같은 "지금 쓰는 플랜"이었고, 배지 유무로 카드 제목 높이가 어긋났다.)
