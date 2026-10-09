# 013 계약

## 사용하는 API
[012](../012-track-api/contract.md)의 `POST`·`PATCH`·`DELETE /jobs/{jobId}/tracks…`, 타임라인 `tracks[]`, `GET /jobs`의 `trackCount`.

## 시각 유틸 — `frontend/src/lib/timecode.ts`
```ts
export function parseTimestamp(text: string): number | null;
  // "H:MM:SS" | "MM:SS" | "SS" (앞뒤 공백 무시). 분·초는 0~59, 시는 0 이상. 그 밖엔 null.
export function formatTimestamp(seconds: number, useHours: boolean): string;
  // 초 미만 버림. useHours → "HH:MM:SS", 아니면 "MM:SS" (분은 60 이상 가능: 75:10).
export function useHoursFor(durationSeconds: number | null, startTimes: number[]): boolean;
  // 길이 ≥ 3600, 길이를 모르면 가장 늦은 시작 ≥ 3600
export function formatLength(seconds: number): string;      // 222 → "3:42"
export function formatTotal(seconds: number): string;       // 6480 → "1시간 48분", 300 → "5분"
```
014의 내보내기도 이 함수들을 쓴다 ([export.md](../../docs/contracts/domains/export.md#시각-표기)).

## 컴포넌트

### `TrackList` — `frontend/src/components/track-list.tsx` (client)
```ts
type Track = { id: number; startTime: number; endTime: number | null; title: string | null;
               artist: string | null; confidence: number | null; method: "manual" | "segment" | "embedding" };
type Props = {
  jobId: number;
  tracks: Track[];
  durationSeconds: number | null;
  onChange: (tracks: Track[]) => void;   // 추가·수정·삭제 후 정렬된 새 목록
};
```
| 상태 | 보이는 것 |
|---|---|
| 0개 | "아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요." |
| 정상 | 행 목록 (시작 시각·id 순) |

행 (보기 모드): 시작 시각(모노) · 길이(끝 시각 있을 때) · 곡명 · 아티스트 · 버튼 "수정"(`aria-label="<곡명> 수정"`), "삭제".
행 (편집 모드): 시작·끝·곡명·아티스트 입력 + "저장"·"취소". 저장은 바뀐 키만 `PATCH`. 끝 시각·아티스트를
비우면 `null`로 보낸다.
삭제: "삭제" → 같은 자리에 "삭제할까요?" + "삭제"·"취소" → "삭제"면 `DELETE`.

### `TrackForm` — `frontend/src/components/track-form.tsx` (client)
```ts
type Props = { jobId: number; onAdded: (track: Track) => void };
```
- 입력: 시작 시각(`placeholder="00:14:32"`, 필수), 끝 시각(선택), 곡명(필수), 아티스트(선택). 버튼 "추가".
- 시각 파싱 실패: "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요" (요청 안 함).
- 422: `detail`이 문자열이면 그대로, 배열이면 "입력값을 확인해 주세요". 그 밖 실패: "트랙을 저장하지 못했어요".
- 201이면 `onAdded` 후 입력을 비운다.

### `ResultArea` (011) 확장
- `TrackForm` + `TrackList`를 렌더하고 트랙 상태를 가진다. 초기값은 타임라인 `tracks`.

### `ResultHeader` (011) 확장
```ts
type Props = { …011, trackCount: number; singingSeconds: number };
```
- "총 N곡" 항상, "총 가창시간 1시간 48분"은 `singingSeconds > 0`일 때.

### `JobList` (010) 확장
- `done`/`partial` 행 상태 옆에 `· N곡` (`trackCount`).
