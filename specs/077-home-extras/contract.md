# 077 계약 — 홈 보강

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 [075 계약](../075-service-theme/contract.md)과
`frontend/src/components/ui.ts` 상수를 쓴다(hex·임의 색 금지). 076 계약([076](../076-home-redesign/contract.md))에서 바뀌는 것만 적는다.
시안: `~/Downloads/tracksync_UI/_4/screen.png`(구조 기준, 색·문구는 기준 아님).

## API

### `GET /jobs/stats` (새)
- 인증: 필요(없으면 401 `{"detail": "not authenticated"}` — 기존 `get_current_user`(`api/auth.py`) 그대로).
- 응답 `200`
  ```json
  { "videoCount": 3, "songCount": 4, "activeCount": 1 }
  ```
  | 필드 | 타입 | 뜻 |
  |---|---|---|
  | videoCount | int | 내 작업 중 `status`가 `done`·`partial`인 수 |
  | songCount | int | 내 작업들의 `kind = song` 트랙 수(곡명 없는 후보 포함, `GET /jobs`의 `trackCount`와 같은 기준) |
  | activeCount | int | 내 작업 중 `queued`·`downloading`·`extracting_audio`·`segmenting`인 수 |
- 구현: `api/routers/jobs.py`에 `@router.get("/stats", response_model=JobStatsOut)`. **`@router.get("/{job_id}")`보다 위에** 둔다
  (아래에 두면 `"stats"`가 `job_id: int` 검증에서 422가 된다). 스키마 `JobStatsOut`(`api/schemas.py`, `video_count: int = Field(alias="videoCount")` 식,
  `populate_by_name=True`). 쿼리 3개(각각 `func.count()`), 남의 작업은 세지 않는다.

### `GET /jobs` (변경: 쿼리 매개변수)
| 매개변수 | 타입 | 기본 | 범위 | 범위 밖 |
|---|---|---|---|---|
| limit | int | 20 | 1~100 | 422 (FastAPI 검증 본문) |
| offset | int | 0 | 0 이상 | 422 |

- `Query(JOB_LIST_DEFAULT_LIMIT, ge=1, le=JOB_LIST_MAX_LIMIT)`, `Query(0, ge=0)`. 상수 `JOB_LIST_LIMIT`는 `JOB_LIST_DEFAULT_LIMIT = 20`, `JOB_LIST_MAX_LIMIT = 100`으로 바꾼다.
- 정렬(`created_at DESC, id DESC`)·`total`(내 작업 전체 수)·필드는 그대로. 쿼리에 `.offset(offset).limit(limit)`.
- 매개변수 없는 응답은 지금과 같다(최근 20개).

### `GET /health` (변경 없음)
인증 없음, `200 {"status": "ok"}`. 홈 배지가 부른다(`credentials` 없이).

## `ui.ts` 추가 상수

```ts
export const ICON = "size-4 shrink-0";
```

## 아이콘 (`lucide-react`)

- `frontend/package.json` `dependencies`에 `lucide-react`를 **정확한 버전**(범위 기호 없이, 다른 의존성처럼)으로 추가하고 `pnpm-lock.yaml`을 갱신한다.
- 모든 아이콘: `<Icon aria-hidden="true" className={ICON} />`(크기가 다르면 표에 적은 클래스). 아이콘은 이름에 들어가지 않는다.
- 버튼 상수는 이미 `inline-flex items-center gap-2`라 아이콘을 글자 앞에 두면 된다.

| 자리 | 아이콘 | 클래스 |
|---|---|---|
| 탭 "YouTube 링크" / "파일 업로드" 글자 앞 | `Link2` / `Upload` | `ICON` (탭 버튼에 `inline-flex items-center justify-center gap-2` 추가) |
| "붙여넣기" 버튼 | `ClipboardPaste` | `ICON` |
| "분석 시작" 버튼 | `AudioLines` | `size-5 shrink-0` |
| 다른 플랫폼 칩 | `Lock` | `size-3.5 shrink-0` |
| 가창 구간 안내 줄 | `AudioWaveform` | `mt-0.5 size-5 shrink-0 text-secondary` |
| 분석 모델 카드 제목 앞 | `SlidersHorizontal` | `size-5 shrink-0 text-secondary` (h2에 `flex items-center gap-2`) |
| 통계 카드 "지금까지 정리한 곡" / "분석한 영상" 앞 | `Music` / `Film` | `ICON` |
| 작업 목록 "5초마다 자동 갱신" 앞(기존 점 대신) | `RefreshCw` | `size-3.5 shrink-0 text-secondary` |
| 작업 목록 "전체 기록" 뒤 | `ChevronRight` | `ICON` |
| 작업 목록 안내 줄 앞 | `Info` | `mt-0.5 size-4 shrink-0` (안내 `p`에 `flex items-start gap-2`, 아이콘 뒤 글자 전체 — "결과는 " · `<code>` · " 형식으로…" — 를 **`<span>` 하나로 감싼다**. 감싸지 않으면 flex가 글자 조각마다 칸을 나눠 375px에서 세 칸으로 쪼개진다 — 2026-12-04 설계 대조 점검) |
| 페이지 "이전" 앞 / "다음" 뒤 | `ChevronLeft` / `ChevronRight` | `ICON` |
| 사이드바 "업로드 & 분석" / "분석 결과" 앞 | `AudioLines` / `ListMusic` | `ICON` (항목에 `inline-flex items-center justify-center gap-2 md:justify-start`) |

## 홈 (`frontend/src/app/page.tsx`)

`<header>`를 새 `<HomeHeader>`로 바꾸고, 지금의 `h1`·설명 `p`는 그대로 children으로 넘긴다. 나머지(2단·`JobList`)는 그대로.

## `HomeHeader` (`frontend/src/components/home-header.tsx`, 새, client)

```tsx
export function HomeHeader({ children }: { children: ReactNode }): JSX.Element
```

마운트 때 두 요청을 한 번씩 보낸다(새로고침 없음):
- `fetch(`${API_URL}/health`)` → 200이고 본문이 `{status: "ok"}`면 `connected`, 그 밖(200 아님·모양 다름·예외)은 `down`. 응답 전 `checking`.
- `fetch(`${API_URL}/jobs/stats`, { credentials: "include" })` → 200이고 가드 `isJobStats`(세 필드 모두 number) 통과면 통계, 그 밖(401 포함)은 `null`.

```
header  grid gap-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center
├─ div flex flex-col gap-4
│   ├─ p role="status"  inline-flex w-fit flex-wrap items-center gap-2 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 text-sm
│   │   ├─ span aria-hidden size-2 rounded-full   bg-outline(checking) / bg-tertiary(connected) / bg-error(down)
│   │   ├─ span  상태 문구   text-on-surface(checking·connected) / text-error(down)
│   │   └─ (connected && 통계) span text-on-surface-variant  "· 분석 중 {activeCount}개" 또는 "· 진행 중인 작업 없음"(activeCount 0)
│   └─ {children}
└─ (통계 있을 때만) section aria-label="내 기록"  CARD grid grid-cols-2 divide-x divide-outline-variant p-4 md:p-6 lg:min-w-80
    ├─ div flex flex-col gap-1 pr-4
    │   ├─ p flex items-center gap-2 text-sm text-on-surface-variant   <Music/> "지금까지 정리한 곡"
    │   └─ p text-3xl md:text-4xl font-bold tabular-nums text-on-surface   {songCount.toLocaleString("ko-KR")}<span class="ml-1 text-base font-semibold text-secondary">곡</span>
    └─ div flex flex-col gap-1 pl-4
        ├─ p (같은 클래스)   <Film/> "분석한 영상"
        └─ p (같은 클래스)   {videoCount.toLocaleString("ko-KR")}<span …>개</span>
```

| 상태 | 배지 문구 |
|---|---|
| checking | 분석 서버 확인 중 |
| connected | 분석 서버 연결됨 |
| down | 분석 서버에 연결할 수 없어요 |

## 제출 패널 (`frontend/src/components/submit-panel.tsx`)

- 링크 탭: 링크 줄(`flex gap-2`) 바로 아래
  ```
  div flex flex-wrap items-center gap-2 text-sm
  ├─ span text-on-surface-variant "다른 플랫폼"
  └─ span aria-disabled="true"  inline-flex items-center gap-1.5 rounded-full border border-outline-variant px-3 py-1 text-on-surface-variant opacity-60   <Lock/> "치지직·트위치 지원 예정"
  ```
  칩은 버튼이 아니다(눌러도 아무 일 없음, 탭 순서에 없음).
- 파일 탭: 놓기 칸 마지막 줄 `<p className="text-sm">최대 500MB · 영상 또는 오디오 파일</p>`를 **지운다**(076 안내와 겹침).
- 두 탭 공통: "분석 시작" 버튼 바로 위
  ```
  div flex items-start gap-3 rounded-xl border border-outline-variant bg-surface-container-low p-4
  ├─ <AudioWaveform/>
  └─ div flex flex-col gap-0.5
      ├─ p text-sm font-semibold text-on-surface "가창 구간 자동 감지 · 기본 적용"
      └─ p text-sm text-on-surface-variant "토크·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요"
  ```
- 아이콘은 위 표.

## `lib/format.ts` 추가

```ts
export function formatElapsed(seconds: number): string
```
`Math.round(seconds)`를 `s`라 할 때 `s < 60` → `"{s}초"`, `s < 3600` → `"{분}분 {초}초"`, 그 밖 → `"{시}시간 {분}분"`. 예: 45 → "45초", 78 → "1분 18초", 3725 → "1시간 2분".

## 작업 목록 (`frontend/src/components/job-list.tsx`)

```tsx
export function JobList({ variant = "recent" }: { variant?: "recent" | "all" }): JSX.Element
```

| | `recent`(홈) | `all`(`/jobs`) |
|---|---|---|
| 요청 | `GET /jobs?limit=5&offset=0` | `GET /jobs?limit=20&offset={(page-1)*20}` |
| section `aria-label` | "최근 작업" | "전체 작업" |
| 머리 줄 왼쪽 | h2 "최근 작업" + "총 N건" | "총 N건"만(제목은 페이지 h1) |
| 머리 줄 오른쪽 | (갱신 중) 자동 갱신 표시 + `Link href="/jobs"` "전체 기록"(`LINK`, `inline-flex items-center gap-1`, 뒤 `ChevronRight`) | (갱신 중) 자동 갱신 표시 |
| 아래 | 안내 줄 | 안내 줄 + 페이지 이동 |

- `JobSummary`에 `updatedAt: string`을 더하고 가드도 확인한다(API는 이미 준다).
- `page` 상태(1부터)는 `all`에서만 바뀐다. `page`가 바뀌면 `view`를 `loading`으로 두고 다시 부른다(effect 의존성 `[limit, offset]`). 5초 폴링은 지금 규칙 그대로(현재 페이지를 다시 부름).
- 상태 문구(로딩·401·실패·0개)는 두 variant 모두 076과 같다.
- 페이지 이동(`all`, 작업이 1개 이상일 때, 카드 아래):
  ```
  nav aria-label="페이지"  flex items-center justify-center gap-3
  ├─ button "이전"  BUTTON_OUTLINE_SM, disabled={page === 1}       <ChevronLeft/> 앞
  ├─ span text-sm tabular-nums text-on-surface-variant  "{page} / {pages} 페이지"   (pages = max(1, ceil(total / 20)))
  └─ button "다음"  BUTTON_OUTLINE_SM, disabled={page === pages}   <ChevronRight/> 뒤
  ```
- 열 격자: `md:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem]`(길이 칸 7rem → 8rem). 머리 줄과 행 둘 다.
- 머리 줄 칸 "길이" → "길이 / 걸린 시간".
- 행 날짜 줄: `{formatDateTime(createdAt)} · <span class="font-mono">#{jobId}</span>`.
- 행 길이 칸: `div flex flex-col gap-0.5` 안에 기존 `formatDuration` span, 그리고 `status`가 `done`·`partial`일 때만
  `span text-xs text-on-surface-variant "걸린 시간 {formatElapsed((Date.parse(updatedAt) - Date.parse(createdAt)) / 1000)}"`.
- 자동 갱신 표시: 앞의 점 span을 `RefreshCw` 아이콘으로 바꾸고(문구 그대로), 감싼 `span`에 `inline-flex items-center gap-1.5`를 준다(Tailwind 기본 스타일이 `svg`를 `display:block`으로 둬서, flex가 아니면 아이콘이 글자 위 줄로 밀린다 — 2026-12-04 T10 검토). 안내 줄 앞에 `Info`.

## 전체 기록 화면 (`frontend/src/app/jobs/page.tsx`, 새)

```tsx
export default function JobsPage() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-4 break-keep md:p-8">
      <h1 className="text-2xl md:text-3xl font-bold tracking-tight text-on-surface">전체 작업 기록</h1>
      <JobList variant="all" />
    </main>
  );
}
```
`app/jobs/[jobId]/page.tsx`는 그대로다(같은 폴더의 page와 동적 폴더는 함께 쓸 수 있다 — `frontend/AGENTS.md`에 따라 `node_modules/next/dist/docs/`에서 확인).

## 사이드바 (`frontend/src/components/sidebar.tsx`)

- "분석 결과" `span`을 `Link href="/jobs"`로 바꾼다. `aria-current="page"`는 `pathname === "/jobs" || pathname.startsWith("/jobs/")`일 때.
  `aria-disabled`·`title`과 "목록 화면 없음" 주석은 지운다. 클래스는 "업로드 & 분석" 링크와 같다.
- 아이콘은 위 표.

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 배지 | 분석 서버 확인 중 / 분석 서버 연결됨 / 분석 서버에 연결할 수 없어요 / · 분석 중 {N}개 / · 진행 중인 작업 없음 |
| 통계 카드 | 내 기록(영역 이름) / 지금까지 정리한 곡 / 곡 / 분석한 영상 / 개 |
| 제출 패널 | 다른 플랫폼 / 치지직·트위치 지원 예정 / 가창 구간 자동 감지 · 기본 적용 / 토크·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요 |
| 작업 목록 | 전체 기록 / 길이 / 걸린 시간 / 걸린 시간 {formatElapsed} / #{jobId} / 전체 작업(영역 이름) / 이전 / 다음 / {page} / {pages} 페이지 / 페이지(nav 이름) |
| 전체 기록 화면 | 전체 작업 기록 |

## 내부 인터페이스

- `JobStatsOut`(`src/setlister/api/schemas.py`), `JOB_LIST_DEFAULT_LIMIT`·`JOB_LIST_MAX_LIMIT`(`api/routers/jobs.py`)
- `ICON`(`ui.ts`), `formatElapsed`(`lib/format.ts`), `HomeHeader`(`components/home-header.tsx`), `JobList({ variant })`, `app/jobs/page.tsx`
