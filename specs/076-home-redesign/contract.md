# 076 계약 — 홈 화면

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). API는 바뀌지 않는다(`POST /jobs/youtube`·`POST /jobs/video`·`GET /jobs` 그대로).
색·모양 규칙은 [075 계약](../075-service-theme/contract.md)과 `frontend/src/components/ui.ts` 상수를 쓴다. 컴포넌트에 hex 색·임의 색 금지.
시안: `~/Downloads/tracksync_UI/_4/screen.png`(구조·순서의 기준, 색은 기준 아님).

## 화면 구조 (위에서 아래로)

```
main  mx-auto flex w-full max-w-6xl flex-col gap-8 p-4 break-keep md:p-8
├─ header (히어로)               flex flex-col gap-4
│   ├─ h1                        text-3xl md:text-5xl font-bold tracking-tight leading-tight text-on-surface
│   │    "유튜브 라이브 다시보기에서 부른 곡의" <br/> "<span class=text-secondary>타임라인</span>을 자동으로 정리하세요"
│   └─ p                         max-w-3xl text-base md:text-lg text-on-surface-variant  (설명 문장)
├─ div (2단)                     grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start
│   ├─ <SubmitPanel />           (왼쪽)
│   └─ <AnalysisModelCard />     (오른쪽)
└─ <JobList />
```

- `h1`의 접근 가능한 이름은 `<br/>`를 공백으로 읽어 "유튜브 라이브 다시보기에서 부른 곡의 타임라인을 자동으로 정리하세요"가 된다. `<br/>` 앞뒤 글자 사이에 공백 문자를 둔다
  (`곡의{" "}<br />`), 테스트는 `getByRole("heading", { level: 1, name: "…" })`로 찾는다.
- 설명 문장: "링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아 유튜브 댓글·챕터에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요."

## `ui.ts` 추가 상수

```ts
export const BUTTON_PRIMARY_LG = BUTTON_PRIMARY.replace("h-10", "h-12").replace("px-4", "w-full px-6 text-base");
```

`_SM`과 같은 이유로 높이를 덧붙이지 않고 별도 상수로 둔다(075 계약 "내부 인터페이스").

## 제출 패널 (`frontend/src/components/submit-panel.tsx`)

기존 상태·요청·오류 처리(009·073·074)는 그대로다. 바뀌는 것만:

| 요소 | 계약 |
|---|---|
| 카드 | `CARD p-4 md:p-6` 그대로, 안쪽 간격 `gap-5` |
| 탭 | 그대로(이름 "YouTube 링크"·"파일 업로드", 선택 = 포인트 채움) |
| 링크 라벨 | 입력칸 위 `<label htmlFor={id}>` "YouTube 다시보기 링크", `text-sm font-medium text-on-surface`. `useId()`로 id를 만든다. 입력칸의 기존 `aria-label="YouTube 링크"`는 지운다(라벨이 이름이 된다 — 이름 "YouTube 다시보기 링크"는 기존 e2e의 `/YouTube/`와 맞는다) |
| 링크 줄 | `flex gap-2`: 입력칸(`INPUT`, `min-w-0 flex-1`) + 버튼 "붙여넣기"(`BUTTON_OUTLINE`, `type="button"`, `shrink-0`) |
| 붙여넣기 동작 | `navigator.clipboard.readText()`를 기다려 결과를 링크 값으로 넣고 오류를 지운다. `navigator.clipboard`가 없거나 거절(예외)이면 오류 칸에 "클립보드를 읽을 수 없어요. 직접 붙여넣어 주세요"(`signIn: false`). 제출 중(`submitting`)엔 비활성 |
| 파일 놓기 칸 | 기존 문구 "파일을 여기에 끌어다 놓으세요" 아래 `<p class="text-sm text-on-surface-variant">영상·오디오 파일 · 500MB 이하</p>` |
| 분석 시작 | `BUTTON_PRIMARY_LG`(카드 폭을 채움). 이름 "분석 시작"·비활성 조건 그대로 |

## 분석 모델 카드 (`frontend/src/components/analysis-model-card.tsx`, 새 파일)

```tsx
export function AnalysisModelCard(): JSX.Element
```

상태 없음(서버 호출 없음). 구조:

```
section aria-label="분석 모델"   CARD flex flex-col gap-4 p-4 md:p-6
├─ h2 "분석 모델"                 text-lg font-semibold text-on-surface
├─ p  "요금제에 따라 곡 인식 모델이 달라져요."     text-sm text-on-surface-variant
└─ div role="radiogroup" aria-label="분석 모델 선택"   flex flex-col gap-3
    ├─ label (표준)   flex items-start gap-3 rounded-xl border p-4  border-secondary bg-primary-container/25
    │   ├─ input type="radio" name="analysis-model" value="standard" checked readOnly  (클래스: mt-1 size-4 shrink-0 accent-secondary + FOCUS)
    │   └─ span flex min-w-0 flex-col gap-1           (본문 칸 — 라디오 오른쪽에 세로로 쌓인다)
    │       ├─ span flex flex-wrap items-center gap-2  → "표준"(font-semibold text-on-surface) + 배지 "기본 · 무료"
    │       └─ 설명  span block text-sm text-on-surface-variant
    └─ label (Pro)    flex items-start gap-3 rounded-xl border border-outline-variant p-4 opacity-60 cursor-not-allowed
        ├─ input type="radio" name="analysis-model" value="pro" disabled  (클래스: mt-1 size-4 shrink-0 accent-secondary + FOCUS)
        └─ span flex min-w-0 flex-col gap-1
            ├─ span flex flex-wrap items-center gap-2  → "Pro" + 배지 "준비 중"
            ├─ 설명  span block text-sm text-on-surface-variant
            └─ 기능 3줄  span flex flex-col gap-0.5 안에 각각 span block text-sm text-on-surface-variant, 줄 앞 aria-hidden "·"
```

(2026-12-04 설계 대조 점검에서 보완: 처음 계약에 label 안 배치가 없어 라디오·제목·배지가 간격 없이 한 줄로 붙었다. 시안 `_4`처럼 라디오는 왼쪽, 제목+배지 줄 아래 설명이 같은 들여쓰기로 쌓인다.)

`<label>` 안에는 phrasing 요소만 둔다(HTML 규칙: `<p>`·`<ul>`·`<div>` 금지). 그래서 설명·기능 줄은 `span block`이다.

배지: `rounded-full border border-outline-variant px-2 py-0.5 text-xs font-semibold text-on-surface-variant`.

| 문구 | 값 |
|---|---|
| 표준 설명 | "TrackSync가 학습한 기본 모델로 노래 구간을 찾아요. 곡명은 결과 화면에서 확인하고 채워요." |
| Pro 설명 | "더 정밀하게 튜닝한 곡 인식 모델로 분석해요." |
| Pro 기능 | "튜닝한 상위 곡 인식 모델" / "제공되는 모든 기능" / "고도화 서비스 우선 제공" |

- "표준" 라디오는 `checked` + `readOnly`(React 제어 경고 방지). "Pro"는 `disabled`라 눌러도 선택이 바뀌지 않는다.
- 카드는 제출에 관여하지 않는다: `SubmitPanel`의 요청 본문은 지금과 같다(`{ url }` / `FormData{file}`).

## 최근 작업 목록 (`frontend/src/components/job-list.tsx`)

상태(로딩·실패·비로그인·빈 목록)와 문구, 5초 폴링, 행 클릭·Enter 이동은 그대로다. 작업이 1개 이상일 때의 모양만 바뀐다.

```
section aria-label="최근 작업"
├─ div  flex flex-wrap items-baseline justify-between gap-2
│   ├─ div flex items-baseline gap-3
│   │   ├─ h2 "최근 작업"                       text-xl font-semibold text-on-surface
│   │   └─ span "총 {total}건"                   rounded-full border border-outline-variant px-2.5 py-0.5 text-sm text-on-surface-variant
│   └─ span "5초마다 자동 갱신"   (폴링 중일 때만)   text-sm text-on-surface-variant  (앞에 aria-hidden 점 size-2 rounded-full bg-secondary)
└─ div  CARD overflow-hidden
    ├─ div aria-hidden="true"  hidden md:grid md:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_7rem_6rem] md:gap-4
    │      border-b border-outline-variant bg-surface-container-low px-4 py-2 text-xs font-semibold text-on-surface-variant
    │      칸: "" · "영상 정보" · "플랫폼" · "분석 상태" · "길이" · ""
    ├─ div  divide-y divide-outline-variant
    │   └─ 행(role="link", 기존 동작)  md:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_7rem_6rem]
    │       ├─ div relative shrink-0  → <Thumbnail width={112} height={63} />
    │       │     + durationSeconds !== null 이면 span  absolute right-1 bottom-1 rounded px-1 font-mono text-xs tabular-nums bg-surface-container-lowest/90 text-on-surface
    │       │       글자 = formatTimestamp(durationSeconds, durationSeconds >= 3600)   (lib/timecode.ts)
    │       ├─ 제목·날짜 (그대로)
    │       ├─ 플랫폼 배지 (그대로)
    │       ├─ 상태 칸 (그대로)
    │       ├─ 길이 formatDuration (그대로)
    │       └─ span aria-hidden="true" "결과 보기 →"   hidden md:inline text-sm font-semibold text-secondary
    └─ p  border-t border-outline-variant bg-surface-container-low px-4 py-3 text-sm text-on-surface-variant
           결과는 <code class="font-mono">00:14:32 아티스트 - 곡명</code> 형식으로 복사할 수 있어요   (기존 문구, 카드 안으로 이동)
```

- 폴링 중 = 마지막 응답이 `ready`이고 `jobs` 중 끝나지 않은 작업(`!isFinished`)이 있다. 기존 `load()`가 다음 요청을 예약하는 조건과 같은 식을 쓴다.
- "결과 보기"는 `aria-hidden`이다: 행 전체가 이미 링크라 안에 버튼을 두지 않는다(중첩된 상호작용 금지).
- 썸네일 위 시각 배지는 썸네일 placeholder(`null`/비 https)에도 붙는다(길이를 알면).
- 배지는 `bg-primary`+`text-on-primary`를 쓰지 않는다: 075의 `ui-classes.test.ts`가 그 조합을 주 버튼 복사본으로 막는다. 대신 바탕색 반투명 알약(`bg-surface-container-lowest/90 text-on-surface`, 라이트는 흰 바탕·검정 글자, 다크는 검정 바탕·흰 글자)이다.

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| h1 | 유튜브 라이브 다시보기에서 부른 곡의 / 타임라인을 자동으로 정리하세요 |
| 설명 | 링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아 유튜브 댓글·챕터에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요. |
| 링크 라벨 | YouTube 다시보기 링크 |
| 붙여넣기 버튼 | 붙여넣기 |
| 클립보드 실패 | 클립보드를 읽을 수 없어요. 직접 붙여넣어 주세요 |
| 파일 안내 | 영상·오디오 파일 · 500MB 이하 |
| 모델 카드 | 분석 모델 / 요금제에 따라 곡 인식 모델이 달라져요. / 분석 모델 선택 / 표준 / 기본 · 무료 / Pro / 준비 중 + 위 설명·기능 |
| 작업 목록 | 영상 정보 / 플랫폼 / 분석 상태 / 길이 / 결과 보기 → / 5초마다 자동 갱신 |

## 내부 인터페이스

- `BUTTON_PRIMARY_LG` (`frontend/src/components/ui.ts`)
- `AnalysisModelCard` (`frontend/src/components/analysis-model-card.tsx`)
- 나머지 컴포넌트 props 변경 없음.
