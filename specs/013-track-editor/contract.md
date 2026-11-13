# 013 계약

## 사용하는 API
[012](../012-track-api/contract.md)의 `POST`·`PATCH`·`DELETE /jobs/{jobId}/tracks…`, 타임라인 `tracks[]`, `GET /jobs`의 `trackCount`.

## 트랙 타입·요청·정렬 — `frontend/src/lib/tracks.ts`
```ts
export type Track = { id: number; startTime: number; endTime: number | null; title: string | null;
                      artist: string | null; confidence: number | null; method: "manual" | "segment" | "embedding" };
export function isTrack(value: unknown): value is Track;           // 012의 TrackOut 한 줄 — 모든 필드를 검사
export function isTrackList(value: unknown): value is Track[];     // 타임라인 `tracks`
export function sortTracks(tracks: Track[]): Track[];              // 시작 시각 오름차순, 같으면 id (012의 정렬). 새 배열
export function singingSeconds(tracks: Track[]): number;           // 끝 시각 있는 트랙의 (끝 − 시작) 합 (W-52)

type TrackResult = { kind: "ok"; track: Track } | { kind: "invalid"; message: string } | { kind: "failed" };
export function createTrack(jobId: number, body: TrackCreateBody): Promise<TrackResult>;        // POST  → 201
export function updateTrack(jobId: number, trackId: number, body: TrackUpdateBody): Promise<TrackResult>; // PATCH → 200
export function deleteTrack(jobId: number, trackId: number): Promise<boolean>;                  // DELETE → 204면 true
export function failureMessage(result: Exclude<TrackResult, { kind: "ok" }>): string;          // invalid → 그 메시지, failed → "트랙을 저장하지 못했어요"
```
- 요청은 `credentials: "include"`, JSON 본문, 주소는 `lib/auth.ts`의 `API_URL` + `/jobs/{jobId}/tracks[/{trackId}]`.
- 응답 본문(201·200)은 `isTrack`으로 좁힌다 (`as` 단언 없음). 가드를 못 통과하면 `failed`.
- 422 → `invalid`: `detail`이 문자열이면 그 문자열, 배열이면 "입력값을 확인해 주세요". 본문 모양이 그 밖이면 `failed` ([012 계약](../012-track-api/contract.md#422-에러-본문)).
  _2026-10-11 014에서 갱신: 문자열 `detail`은 그대로 보이지 않는다 — 알려진 세 문구는 한국어로("끝 시각은 시작 시각보다 늦어야 해요" · "시작 시각이 영상 길이를 넘어요" · "끝 시각이 영상 길이를 넘어요"), 그 밖의 문자열은 배열과 같이 "입력값을 확인해 주세요". `lib/tracks.ts` 한 곳에서 바꾼다 ([014 계약](../014-comment-export/contract.md#서버-422-한국어-문구-r8--frontendsrclibtracksts))._
  422가 아닌 비정상 응답·네트워크 오류도 `failed`.
- `TrackCreateBody = { startTime: number; endTime?: number; title: string; artist?: string }` — 없는 값은 키를 보내지 않는다 (012: 빈 문자열 불가).
  `TrackUpdateBody = { startTime?: number; endTime?: number | null; title?: string; artist?: string | null }` — **바뀐 키만** 싣는다.
  끝 시각·아티스트를 비우면 `null` ([012의 부재 vs null](../012-track-api/contract.md#patch-jobsjobidtrackstrackid): 키가 없으면 그대로, `null`이면 지움).

## 시각 유틸 — `frontend/src/lib/timecode.ts`
```ts
export const TIMESTAMP_FORMAT_ERROR: string;   // "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요" — 추가 폼·편집 행이 같이 쓴다
export function parseTimestamp(text: string): number | null;
  // "H:MM:SS" | "MM:SS" | "SS" (앞뒤 공백 무시). 분·초는 0~59, 시는 0 이상. 그 밖엔 null.
export function formatTimestamp(seconds: number, useHours: boolean): string;
  // 초 미만 버림. useHours → "HH:MM:SS", 아니면 "MM:SS" (분은 60 이상 가능: 75:10).
export function hoursFor(durationSeconds: number | null, startTimes: number[]): boolean; // 2026-10-11 025에서 갱신: 옛 이름 useHoursFor
  // 길이 ≥ 3600, 길이를 모르면 가장 늦은 시작 ≥ 3600
export function formatLength(seconds: number): string;      // 222 → "3:42" (분은 한 자리부터, 초 미만 버림)
```
- 총 가창시간은 새 함수 없이 `lib/format.ts`의 `formatDuration`을 쓴다 (6480 → "1시간 48분", 300 → "5분" — 이미 같은 규칙).
- `parseTimestamp`는 각 칸이 숫자뿐이고(앞의 0 허용) 분·초가 0~59이며 합이 안전한 정수일 때만 값을 낸다. `SS` 한 칸도 0~59다 (`"90"` → null — 시간은 `1:30`으로 쓴다).
014의 내보내기도 이 함수들을 쓴다 ([export.md](../../docs/contracts/domains/export.md#시각-표기)).

## 컴포넌트

> 2026-11-13 026에서 갱신: `Track`·`TrackUpdateBody`에 `note: string | null` 추가, `TrackRow` 편집 폼에 메모
> 입력 추가, 보기 모드에 메모 표시 — 상세는 [026 계약](../026-track-note/contract.md).

### `TrackList` — `frontend/src/components/track-list.tsx` (client)
```ts
type Props = {
  jobId: number;
  tracks: Track[];                       // `lib/tracks.ts`의 Track. 부모가 정렬해 넘긴다 (시작 시각, id 순)
  durationSeconds: number | null;
  onChange: (tracks: Track[]) => void;   // 수정·삭제 후 정렬된 새 목록
};
```
(구현은 태스크 순서대로 props를 늘린다 — 처음엔 `tracks`·`durationSeconds`만, 수정·삭제가 붙을 때 `jobId`·`onChange`.)

`<section aria-label="트랙 목록" tabIndex={-1}>`. 시각은 `hoursFor(durationSeconds, 시작 시각들)`(025에서 갱신: 옛 이름 `useHoursFor`)로 한 번 정해 모든 행이 같은 형식이다.
| 상태 | 보이는 것 |
|---|---|
| 0개 | "아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요." |
| 정상 | 행 목록 (시작 시각·id 순) |

행 (보기 모드): 시작 시각(`font-mono`, `tabular-nums`) · 길이(끝 시각 있을 때, `formatLength`) · 곡명(`title`이 null이면 "제목 없음" — _015에서 갱신: 보이는 문구는 배지 "곡명 입력 필요", `aria-label`만 "제목 없음"_) · 아티스트 ·
버튼 "수정"(`aria-label="<곡명> 수정"`), "삭제"(`aria-label="<곡명> 삭제"`).
행 (편집 모드): 시작·끝·곡명·아티스트 입력 + "저장"·"취소". `<form aria-label="<곡명> 편집">`이고 입력의 이름(`aria-label`)은 "시작 시각"·"끝 시각"·"곡명"·"아티스트"다. 입력의 초기값은 보기 모드와 같은 표기(끝 시각·아티스트가 없으면 빈 칸).
- 저장은 **바뀐 키만** `PATCH`한다 — 입력 문자열이 편집을 연 때와 다른 필드만 (그대로면 키를 싣지 않는다. 초 미만이 있는 시각을 건드리지 않았는데 바뀐 걸로 치지 않는다).
  끝 시각·아티스트를 비우면 `null`로 보낸다. 시작 시각·곡명은 비워도 `null`을 보내지 않는다 (012: null 불가) — 곡명은 빈 문자열이 그대로 가서 서버가 422로 거절한다.
  글자는 앞뒤 공백을 지우고 보낸다.
- 시각 칸이 형식에 안 맞으면 요청하지 않고 "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요" (행 안, `role="alert"`). 서버 422·그 밖의 실패 문구는 `TrackForm`과 같다.
- 저장하는 동안 버튼은 `disabled`. 성공하면 보기 모드로 돌아오고 `onChange`(바뀐 트랙을 반영해 정렬한 목록).
- "취소"·`Escape`: 입력을 버리고 보기 모드, 요청 없음.
- 삭제(확인 중에 요청이 나가 있으면 "삭제"·"취소"는 `aria-disabled="true"`이고 눌러도 무시한다 — `disabled`가 아니라서 포커스를 잃지 않는다): "삭제" → 같은 자리에 "삭제할까요?"(`role="group"`, `aria-label="<곡명> 삭제 확인"`) + "삭제"·"취소". "삭제"면 `DELETE`,
  성공이면 행이 사라지고 `onChange`. "취소"·`Escape`면 요청 없이 닫힌다. 실패하면 확인이 열린 채 "트랙을 삭제하지 못했어요".
- 포커스(키보드 조작): "수정"을 누르면 시작 시각 입력으로, "삭제"를 누르면 "취소" 버튼(되돌릴 수 없는 쪽이 기본이 아니게)으로 옮겨 간다.
  편집·확인을 닫으면(취소·`Escape`·저장 성공) 그걸 연 버튼으로 돌아간다. 삭제 성공으로 행이 사라지면 `트랙 목록` 영역으로 간다.
  모든 조작은 키보드만으로 된다 (입력에서 Enter = 저장).

### `TrackForm` — `frontend/src/components/track-form.tsx` (client)
```ts
type Props = { jobId: number; onAdded: (track: Track) => void };
```
- `<form aria-label="트랙 추가">`. 입력(각 `<label>`이 이름 — "시작 시각"·"끝 시각"·"곡명"·"아티스트"): 시작 시각(`placeholder="00:14:32"`, 필수), 끝 시각(`placeholder="선택"`), 곡명(필수), 아티스트(`placeholder="선택"`). 버튼 "추가".
  필수는 HTML `required`다 (비어 있으면 브라우저가 제출을 막는다 — 별도 문구 없음).
- 시각 파싱 실패(시작 또는 끝): "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요" (요청 안 함). 오류는 `role="alert"`.
- 422: `detail`이 문자열이면 그대로, 배열이면 "입력값을 확인해 주세요". 그 밖 실패: "트랙을 저장하지 못했어요". _2026-10-11 014에서 갱신: 문자열도 그대로 보이지 않고 위 `lib/tracks.ts`의 한국어 문구로 바뀐다._
- 요청 중엔 "추가"가 `disabled`. 201이면 `onAdded(track)` 후 입력과 오류를 비운다 (시작 시각 입력으로 포커스 — 이어서 다음 곡을 넣는다).
- 끝 시각·아티스트는 비어 있으면 키를 보내지 않는다. 글자는 앞뒤 공백을 지우고 보낸다.

### `JobView` (011) 확장 — 트랙 상태는 여기 있다
- 트랙 목록은 `timeline.tracks` 하나다. 헤더(`ResultHeader`)와 결과 영역(`ResultArea`)이 같은 목록을 봐야 하므로 둘의 부모인 `JobView`가 갖는다
  (011의 "ResultArea가 상태를 가진다"는 이 때문에 바꾼다). 새 목록이 오면(`onChange`, `onAdded`) `setTimeline`으로 `tracks`를 바꾼다.
- `GET /timeline/{id}` 가드에 `tracks`(`isTrackList`)가 필수로 붙는다 — 없거나 모양이 틀리면 011과 같은 "작업 상태를 불러오지 못했어요".
  작업이 진행 중이다 끝나서 타임라인을 다시 받으면 `tracks`도 새 값으로 바뀐다 (그때까진 결과 영역이 없어 편집 중인 것이 없다).

### `ResultArea` (011) 확장 — `frontend/src/components/result-area.tsx`
```ts
type Props = { jobId: number; tracks: Track[]; durationSeconds: number | null; onChange: (tracks: Track[]) => void };
```
- 011의 임시 문구 "처리가 끝났어요"를 없애고, `<section aria-label="분석 결과">` 안에 `<h2>트랙</h2>` + `TrackForm` + `TrackList`를 둔다.
  `TrackForm.onAdded`는 `sortTracks([...tracks, track])`를 `onChange`로 올린다. 구현은 태스크 순서대로 props를 늘린다 (처음엔 `tracks`·`durationSeconds`만).
- 헤더·결과 영역은 `done`·`partial`에서만 보인다 (011과 같음). 014가 내보내기를 이 영역에 붙인다.

### `ResultHeader` (011) 확장
```ts
type Props = { …011, trackCount: number; singingSeconds: number };
```
- "총 N곡" 항상, "총 가창시간 1시간 48분"은 `singingSeconds > 0`일 때 (`formatDuration`, ~~둘 다 `font-mono`~~). _2026-10-11 014에서 갱신: 헤더 메타 줄은 본문 폰트 + `tabular-nums`이고 `font-mono`는 쓰지 않는다 ([014 계약](../014-comment-export/contract.md#결과-헤더-글꼴-r7--frontendsrccomponentsresult-headertsx))._
  `JobView`가 `trackCount = tracks.length`(곡명 없는 후보 포함), `singingSeconds = singingSeconds(tracks)`를 넘긴다. _015에서 갱신: `untitledCount`가 붙어 0보다 크면 "곡명 미정 N개"를 보인다 ([015 계약](../015-segment-pipeline/contract.md))._
  1분 미만이면 "총 가창시간 0분"이 된다 (`formatDuration`의 내림 규칙 그대로 — 새 수치를 만들지 않는다).

### `JobList` (010) 확장
- 목록 본문 가드에 `trackCount: number`가 붙는다 (없으면 실패 상태).
- `done`/`partial` 행 상태 문구 뒤에 ` · N곡` (`완료 · 18곡`, 한 요소 안의 문자열). 그 밖 상태는 그대로 (곡 수 없음).
