# 024 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 이 변경은 `GET /jobs/{jobId}`의 응답 의미와 필드 하나(추가만),
결과 화면의 진행 바 규칙을 바꾼다.

## API

### `GET /jobs/{jobId}` (001 계약에서 갱신)
- 인증·에러는 그대로 (401, 없거나 남의 작업이면 404 `{"detail": "no job with that id"}`).
- 응답 `200`
  ```json
  {
    "status": "segmenting",
    "progressText": "분석 중 (2/5)",
    "steps": [
      {"label": "대기열 등록", "done": true},
      {"label": "다운로드", "done": true},
      {"label": "오디오 추출", "done": true},
      {"label": "세그먼트 생성", "done": false}
    ],
    "progress": {"done": 2, "total": 5},
    "updatedAt": "2026-10-10T12:34:56Z"
  }
  ```
  | 필드 | 타입 | 설명 |
  |---|---|---|
  | status, progressText, updatedAt | 001·011과 같음 | 변경 없음 |
  | steps | `{label, done}[4]` | **의미가 바뀐다**: `done`은 그 단계가 끝났을 때만 true. 아래 표 |
  | progress | `{done, total}` \| null | **새 필드(추가만)**. 청크가 없으면 null. `done` = `done` 상태 청크 수, `total` = 전체 청크 수. `GET /jobs`의 `jobs[].progress`와 같은 모양 |

  `steps`의 `done` (라벨 순서: 대기열 등록, 다운로드, 오디오 추출, 세그먼트 생성)
  | status | done |
  |---|---|
  | `queued` | false, false, false, false |
  | `downloading` | true, false, false, false |
  | `extracting_audio` | true, true, false, false |
  | `segmenting` | true, true, true, false |
  | `done` · `partial` | true, true, true, true |
  | `failed` | false, false, false, false (Source의 status가 실패 시 덮어써져서 어느 단계까지 갔는지 모른다 — 그대로) |

  업로드 작업은 `downloading`을 거치지 않는다(`queued` → `extracting_audio`). `_steps`는 플랫폼을 구분하지 않으므로 업로드의
  `extracting_audio`도 위 표 그대로 "다운로드"가 true다 — 지금 동작과 같고, 이 스펙은 바꾸지 않는다.
  > 2026-10-11 025에서 갱신: 업로드 작업의 `steps`는 "다운로드"가 없는 3개가 됐다. 위 4단계 표는 YouTube·`platform` null에만 적용된다. ([025 계약](../025-cleanup-bundle/contract.md))
- 구현: `api/schemas.py`의 `JobStatusOut`에 `progress: JobProgressOut | None` 추가(`JobProgressOut`은 010이 만든 것을 그대로 쓴다, `JobStatusOut`보다 먼저 정의).
  `api/routers/jobs.py`의 `_steps`가 `index < reached`로 계산하고, 청크 집계 `_chunk_progress(chunks)`(청크가 없으면 None)를 `progressText`와 `progress`가 함께 쓴다.

## 화면

### `JobView` — `frontend/src/components/job-view.tsx`
- `GET /jobs/{id}` 본문 타입 가드가 `progress`를 요구한다: `null` 또는 `{done: number, total: number}`. 그 밖이면 가드를 통과하지 못해 "작업 상태를 불러오지 못했어요"
  (011과 같은 규칙). 가드는 `lib/job-status.ts`의 `isChunkProgress`를 쓴다 — `job-list.tsx`의 `progress` 검사를 거기로 옮겨 목록과 결과 화면이 함께 쓴다.
- 진행 중 상태에서 `JobProgress`에 `status`와 `progress`를 넘긴다.

### `JobProgress` — `frontend/src/components/job-progress.tsx` (011 계약에서 갱신)
```ts
type Props = {
  status: JobStatus;
  progressText: string;
  steps: { label: string; done: boolean }[];
  progress: ChunkProgress | null;   // { done: number; total: number }
};
```
- 진행 바 값:
  - `status === "segmenting"`이고 `progress`가 있으면 **청크 진행**: 값 = `progress.done / progress.total`, `aria-valuenow`=`progress.done`, `aria-valuemax`=`progress.total`.
  - 그 밖(`queued`·`downloading`·`extracting_audio`, `progress`가 없는 `segmenting`)은 **완료 단계 수 / 전체 단계 수**: `aria-valuenow`=`done: true`인 단계 수, `aria-valuemax`=`steps.length`.
  - `role="progressbar"`, `aria-valuemin=0`, 너비 % = 보이는 값 그대로. 문자열(`progressText`)은 파싱하지 않는다.
- 단계 체크리스트는 `steps[].done`을 그대로 그린다 (완료 "✓"/"완료", 아직 "○"/"대기"). 문구·마크업·토큰은 011 그대로.

### 공유 타입 — `frontend/src/lib/job-status.ts`
```ts
export type ChunkProgress = { done: number; total: number };
export function isChunkProgress(value: unknown): value is ChunkProgress;
```

## 문서 갱신
- `docs/contracts/domains/ingestion.md` "진행 표현 규칙": `steps`는 끝난 단계만 true (위 표), `progress` 필드, 바 규칙.
- 001 계약과 011 계약: 옛 규칙 옆에 "024에서 갱신: …" 메모만 덧붙인다 (Done 스펙은 기록).
- `docs/contracts/README.md` 색인의 `GET /jobs/{jobId}` 행에 024 추가.
