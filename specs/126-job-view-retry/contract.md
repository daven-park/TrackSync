# 126 계약 — JobView 재시도

## 1. `JobView` — `frontend/src/components/job-view.tsx`

- 새 상수 `MAX_FAILURES = 3`(`POLL_MS` 옆). 의미: 한 종류의 요청이 연달아 이만큼 "failed"면 포기한다.
- `fetchBody`의 분류(`ok`·`signedOut`·`notFound`·`failed`)는 그대로.
- 작업 폴링(`poll`)
  - `ok` → 연속 실패 수 0, 지금과 같이 처리.
  - `signedOut`·`notFound` → 지금처럼 바로 `fail(kind)`.
  - `failed` → 연속 실패 수 +1. `MAX_FAILURES` 미만이면 `setTimeout(poll, POLL_MS)`로 다시, 같으면 `fail("failed")`.
- 타임라인(`loadTimeline`): 같은 규칙, 별도 카운터. 재시도는 `setTimeout(loadTimeline, POLL_MS)`. 언마운트·`fail` 뒤에는 어떤 타이머도 요청을 보내지 않는다(작업·타임라인 타이머 둘 다 `stop`에서 지운다).
- 문구 `PROBLEMS`·렌더링 JSX는 바꾸지 않는다.

## 2. 011·024 계약과의 관계

011 contract 화면 표의 "그 밖의 실패" 행과 024의 가드 실패 문장은 이 스펙부터 "연달아 3번(126)"으로 읽는다(011 표에 표시).

## 3. 테스트 (`frontend/src/components/job-view.test.tsx`)

가짜 타이머(`vi.useFakeTimers()` + `advanceTimersByTimeAsync`)로 4초씩 진행한다.

| 테스트 이름 | 기대 |
|---|---|
| `retries a failed refresh and keeps polling` | 응답 순서 segmenting → 500 → segmenting: 4초·8초 뒤 오류 문구 없음, 진행 상황 영역 있음, 작업 요청 3번 이상 |
| `gives up after three failed refreshes in a row` | segmenting 뒤 500·모양 틀림(`null`)·네트워크 오류(reject) 차례로: 2번째 실패 뒤 문구 없음, 3번째 실패 뒤 문구 있음, 이후 60초 동안 작업 요청 수 그대로(4) |
| `retries a failed timeline load` | 타임라인 500 한 번 뒤 정상: `done` 작업의 결과 영역("분석 결과")이 보이고 문구 없음 |
| `gives up after the timeline fails three times` | 타임라인 계속 500: 0초·4초 뒤 문구 없음, 8초 뒤 문구 있음, 타임라인 요청 3번 |

기존 실패 테스트(`shows a load failure when the response is unusable`, `…progress field is malformed`, `…malformed segments`, `…timeline tracks are malformed`, `rejects a timeline with a non-string source url`, `stops polling when a refresh fails`)는
기대(문구가 보임)를 유지하되 가짜 타이머로 8초를 진행한 뒤 확인하도록 바꾼다. `stops polling when a refresh fails`는 위 `gives up…` 테스트로 대체해도 된다. 401·404 테스트는 바꾸지 않는다.
