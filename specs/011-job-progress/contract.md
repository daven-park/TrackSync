# 011 계약

## 사용하는 API
| 호출 | 시점 |
|---|---|
| `GET /jobs/{jobId}` | 마운트 시, 그리고 끝 상태가 아니면 4초마다 |
| `GET /timeline/{jobId}` | 마운트 시 1회, 끝 상태가 되는 순간 1회 더 |

## 화면

### 라우트 — `frontend/src/app/jobs/[jobId]/page.tsx`
- async server component (Next.js 16의 `params: Promise<{ jobId: string }>`). `jobId`가 양의 정수가 아니면
  `notFound()`, 맞으면 `<JobView jobId={Number(jobId)} />`.
- 이 래퍼는 `/* v8 ignore */` 대상 (CONTRIBUTING.md 5.6) — 동작은 `JobView` 테스트와 e2e로 검증.

### `JobView` — `frontend/src/components/job-view.tsx` (client)
```ts
type Props = { jobId: number };
```
| 상태 | 보이는 것 |
|---|---|
| 첫 로딩 | "불러오는 중" |
| 401 | "로그인이 필요해요" + 링크 "로그인하기" |
| 404 | "작업을 찾을 수 없어요" + 링크 "홈으로" |
| 진행 중 | `ResultHeader` + `JobProgress` |
| `done` | `ResultHeader` + `ResultArea` |
| `partial` | `ResultHeader` + 안내 "일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요" + `ResultArea` |
| `failed` | `ResultHeader` + "분석에 실패했어요. 다른 링크나 파일로 다시 시도해 주세요" + 링크 "홈으로" |

- 폴링: 끝 상태가 아니면 4초 뒤 `GET /jobs/{id}`. 끝 상태가 되면 멈추고 타임라인을 다시 부른다. 언마운트 시 정리.

### `ResultHeader` — `frontend/src/components/result-header.tsx`
```ts
type Props = {
  title: string | null;
  platform: "youtube" | "upload" | null;
  durationSeconds: number | null;
  finishedAt: string | null;   // 끝 상태일 때만 updatedAt
};
```
- 제목(없으면 "제목 없음"), 배지 "YouTube"/"파일", 길이 `H시간 M분`/`M분`, `finishedAt`이 있으면 "분석 완료 YYYY.MM.DD HH:mm".
- 013이 `trackCount`, `singingSeconds` props를 추가한다.

### `JobProgress` — `frontend/src/components/job-progress.tsx`
```ts
type Props = { progressText: string; steps: { label: string; done: boolean }[] };
```
- `progressText`, 단계 체크리스트(완료 단계에 체크 아이콘, `aria-label`에 "완료"/"대기"), 진행 바.
- 진행 바 값 = 완료 단계 수 / 4 (`<progress>` 또는 `role="progressbar"` + `aria-valuenow`). 청크 단위 진행은
  `progressText`의 `(n/m)`으로 이미 보이므로 문자열을 파싱하지 않는다.

### `ResultArea` — `frontend/src/components/result-area.tsx`
```ts
type Props = { jobId: number; timeline: Timeline };
```
- 011에선 "처리가 끝났어요"만. 013·014가 트랙 목록·내보내기를 채운다.
