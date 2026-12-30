# 011 계약

## 상태 문구 (한 벌) — 백엔드·홈 목록·결과 화면 공통

| `status` | 문구 | 홈 목록 색 토큰 |
|---|---|---|
| `queued` | 대기 중 | `text-on-surface-variant` |
| `downloading` | 다운로드 중 | `text-primary` |
| `extracting_audio` | 오디오 추출 중 | `text-primary` |
| `segmenting` | 분석 중 | `text-primary` |
| `done` | 완료 | `text-tertiary` |
| `partial` | 부분 완료 | `text-secondary` |
| `failed` | 실패 | `text-error` |

- 백엔드 `progressText` = 위 문구 + 청크가 있으면 ` (완료 청크 수/전체)`. 예: `분석 중 (2/3)`. **"처리 중"은 더 쓰지 않는다** — `segmenting`의 문구가
  "처리 중"에서 "분석 중"으로 바뀐다 (의도한 API 문구 변경, 화면은 이 문자열을 파싱하지 않는다).
- 프론트엔드 매핑은 `frontend/src/lib/job-status.ts` 한 곳:
  ```ts
  export const JOB_STATUSES = ["queued", "downloading", "extracting_audio", "segmenting", "done", "partial", "failed"] as const;
  export type JobStatus = (typeof JOB_STATUSES)[number];
  export const JOB_STATUS: Record<JobStatus, { label: string; className: string }>;   // 위 표
  export function isJobStatus(value: unknown): value is JobStatus;
  export function isFinished(status: JobStatus): boolean;   // done | partial | failed
  ```
  홈 목록(`job-list.tsx`)과 결과 헤더(`result-header.tsx`)가 이 매핑을 쓴다. 문구를 두 번 정의하지 않는다.
- 두 매핑(백엔드 `_STATUS_TEXT`, 프론트 `JOB_STATUS`)은 같은 7개 단어를 가져야 한다 — 하나를 바꾸면 같은 커밋에서 다른 쪽과 도메인 계약
  ([ingestion.md](../../docs/contracts/domains/ingestion.md#진행-표현-규칙-화면이-의존))도 고친다.

## 날짜시간 (UTC 표기)

- API가 돌려주는 **모든** 날짜시간 필드는 `UtcDateTime`(`api/schemas.py`)이라 `Z`로 끝난다 (`2026-10-10T12:34:56Z`).
  현재 필드: `GET /jobs/{id}`의 `updatedAt` (이 스펙이 `UtcDateTime`으로 바꾼다), `GET /jobs`의 `jobs[].createdAt`·`jobs[].updatedAt` (010).
  `GET /timeline/{id}`에는 날짜시간 필드가 없다 — 이후 스펙이 추가하면 `UtcDateTime`을 쓴다.
- 프론트엔드는 `frontend/src/lib/format.ts`의 `formatDateTime(iso: string): string` 하나로 보여준다: 뷰어의 로컬 시각 `YYYY.MM.DD HH:mm`
  (010의 `formatCreated`를 옮긴 것). 같은 파일의 `formatDuration(seconds: number | null): string`도 목록에서 옮긴다 (`H시간 M분` / `M분` / null이면 "—", 분은 내림).

## 사용하는 API
| 호출 | 시점 |
|---|---|
| `GET /jobs/{jobId}` | 마운트 시, 그리고 끝 상태가 아니면 4초마다 |
| `GET /timeline/{jobId}` | 마운트 시 `GET /jobs/{jobId}`와 나란히 1회(헤더용), 진행 중이던 작업이 `done`·`partial`이 되는 순간 1회 더. 처음부터 끝 상태였다면 다시 부르지 않는다 |

요청은 `credentials: "include"`, 주소는 `lib/auth.ts`의 `API_URL`. 응답 본문은 `job-view.tsx`의 타입 가드로 좁힌다 (`as` 단언 없음, CONTRIBUTING.md 3.1) —
`GET /jobs/{id}`: `status`(`isJobStatus`)·`progressText`·`steps[{label, done}]`·`updatedAt` (024에서 `progress`: `isChunkProgress` 또는 null 추가), `GET /timeline/{id}`: `segments`(배열 — 015부터 구간 모양 `isSegmentList`)·`sourceTitle`·`platform`·`durationSeconds`
(028에서 `thumbnailUrl`·`channelName` 추가, [028 계약](../028-video-thumbnail-channel/contract.md)).
HTTP 401 → 로그인 안내, 404 → 없음, 그 밖의 실패(5xx·네트워크 오류·가드를 못 통과한 본문)는 에러 상태. 타임라인 요청도 같은 규칙이다.

## 화면

### 라우트 — `frontend/src/app/jobs/[jobId]/page.tsx`
- async server component (Next.js 16의 `params: Promise<{ jobId: string }>`). `jobId`가 양의 정수(`/^[1-9]\d*$/`, 안전한 정수 범위)가 아니면
  `notFound()`, 맞으면 `<JobView jobId={Number(jobId)} />`.
- 이 래퍼는 `/* v8 ignore */` 대상 (CONTRIBUTING.md 5.6) — 동작은 `JobView` 테스트와 e2e(AC-16)로 검증.

### `JobView` — `frontend/src/components/job-view.tsx` (client)
```ts
type Props = { jobId: number };
```
`<main>` 안에서 한국어 문구에 `break-keep`, 색은 토큰만.

| 상태 | 보이는 것 |
|---|---|
| 첫 로딩 | "불러오는 중" |
| 401 | "로그인이 필요해요" + 링크 "로그인하기" (`/login`) |
| 404 | "작업을 찾을 수 없어요" + 링크 "홈으로" (`/`) |
| 그 밖의 실패 | "작업 상태를 불러오지 못했어요" (폴링 멈춤). [126](../126-job-view-retry/spec.md)부터 같은 요청이 연달아 3번 실패할 때만 |
| 진행 중(`queued`·`downloading`·`extracting_audio`·`segmenting`) | `ResultHeader` + `JobProgress` |
| `done` | `ResultHeader` + `ResultArea` |
| `partial` | `ResultHeader` + 안내 "일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요" + `ResultArea` |
| `failed` | `ResultHeader` + "분석에 실패했어요. 다른 링크나 파일로 다시 시도해 주세요" + 링크 "홈으로" |

- `ResultHeader`는 타임라인과 작업 상태가 모두 도착한 뒤에 나온다 (그 전에 "제목 없음"이 깜빡이지 않게).
- 폴링: 끝 상태가 아니면 4초 뒤(`setTimeout`) `GET /jobs/{id}`. 끝 상태가 되면 멈추고(`done`·`partial`이면 타임라인을 다시 부른다),
  요청이 401·404·실패면 그 상태로 바꾸고 멈춘다. 언마운트 시 타이머를 지우고, 늦게 도착한 응답은 버린다.

### `ResultHeader` — `frontend/src/components/result-header.tsx`
```ts
type Props = {
  title: string | null;
  platform: "youtube" | "upload" | null;
  durationSeconds: number | null;
  status: JobStatus;
  finishedAt: string | null;   // done·partial일 때만 JobView가 updatedAt을 넘긴다
};
```
- `<h1>` 제목(없으면 "제목 없음"), 배지 "YouTube"/"파일"(platform이 null이면 없음), 길이(`formatDuration`, null이면 표시 안 함),
  상태 문구(`JOB_STATUS[status]`, 홈 목록과 같은 색), `finishedAt`이 있으면 "분석 완료 " + `formatDateTime(finishedAt)` (로컬 `YYYY.MM.DD HH:mm`, ~~`font-mono`~~). _2026-10-11 014에서 갱신: 헤더 메타 줄은 `font-mono`가 아니라 본문 폰트 + `tabular-nums`다 ([014 계약](../014-comment-export/contract.md#결과-헤더-글꼴-r7--frontendsrccomponentsresult-headertsx))._
- 013이 `trackCount`, `singingSeconds` props를 추가한다.
- _2026-11-13 028에서 갱신: `thumbnailUrl: string | null`, `channelName: string | null` props가 추가됐다. 썸네일은 제목
  근처(120×68px), 채널명은 메타 줄에 — 둘 다 값이 없으면(또는 썸네일이 `https://`가 아니면) 그 요소를 그리지
  않는다(placeholder 없음, 010의 목록 행과 다름) ([028 계약](../028-video-thumbnail-channel/contract.md))._

### `JobProgress` — `frontend/src/components/job-progress.tsx`
```ts
type Props = { progressText: string; steps: { label: string; done: boolean }[] };
```
- `progressText`, 단계 체크리스트(완료 단계에 체크 아이콘, 아이콘에 `role="img"`와 `aria-label` "완료"/"대기"), 진행 바.
- 진행 바 값 = 완료 단계 수 / 전체 단계 수 (`role="progressbar"`, `aria-valuenow`=완료 단계 수, `aria-valuemax`=`steps.length`, 지금은 4).
  > 2026-10-11 025에서 갱신: 업로드 작업은 `steps`가 3개라 `aria-valuemax`가 3이다. 분모를 받은 `steps.length`로 계산하므로 컴포넌트는 그대로다. ([025 계약](../025-cleanup-bundle/contract.md))
  청크 단위 진행은 `progressText`의 `(n/m)`으로 이미 보이므로 문자열을 파싱하지 않는다.
  > 024에서 갱신: `segmenting`이고 `progress`(`GET /jobs/{id}`의 새 필드)가 있으면 바는 청크 진행(완료/전체)이고, `aria-valuenow`·`aria-valuemax`도 그 값이다.
  > 그 밖의 진행 중 상태는 위 규칙 그대로다. `steps`도 끝난 단계만 `done`이 된다. ([024 계약](../024-progress-accuracy/contract.md))

### `ResultArea` — `frontend/src/components/result-area.tsx`
- 011에선 props 없이 "처리가 끝났어요"만 보인다 (쓰지 않는 props를 미리 만들지 않는다). 013이 `jobId`·`timeline`(job-view.tsx가 가드로 좁힌 타임라인 본문)을
  props로 추가하며 트랙 목록을, 014가 내보내기를 채운다.

## 홈 목록(010) 변경 — `frontend/src/components/job-list.tsx`
- 상태 칸: 상태 문구(`JOB_STATUS[status].label`)를 보여준다. `segmenting`이고 `progress`가 있을 때만 `분석 중 2/5` + 진행 바(010과 같은 마크업),
  `progress`가 없으면 문구만. 다운로드·오디오 추출 중 작업은 이제 "다운로드 중" / "오디오 추출 중"이다 ("대기 중"은 `queued`만).
  끝 상태는 progress가 있어도 숫자·바를 보이지 않는다 (010과 같음).
- 제출 시각은 `formatDateTime`, 길이는 `formatDuration` (`lib/format.ts`).
- 타입 가드의 `JOB_STATUSES`·`isFinished`는 `lib/job-status.ts`로 옮긴다. 타입 가드 도우미 `isRecord`는 `lib/guards.ts`로 옮겨 `job-list.tsx`·`job-view.tsx`가 함께 쓴다.
- 플랫폼 배지("YouTube"/"파일")와 `platform` 타입 가드는 `frontend/src/components/platform-badge.tsx`(`PlatformBadge`·`Platform`·`isPlatform`)로 옮겨 목록과 헤더가 함께 쓴다.
