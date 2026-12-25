# 103 태스크 — 구간 겹침·배타 시간 프런트 함수

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).

공통
- **구현은 Codex**(codex-relay). 커밋 트레일러 `Task: 103-T<n>` + `Co-Authored-By: Codex <noreply@openai.com>`.
- 모든 Codex 태스크의 파일은 둘뿐이다: 소스 `frontend/src/lib/segments.ts`, 테스트 `frontend/src/lib/segments.test.ts`(새 `it`를 파일 끝에 덧붙인다).
- VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (Node 22, 커버리지 구문·분기·함수·라인 100%).
  Windows에서는 `--pool forks --maxWorkers 2`(threads는 기존 TZ 테스트가 깨진다).
- 값·이름은 [contract.md](contract.md)에서 **그대로 복사**한다. 초 값은 `toBeCloseTo(x, 9)`, 라벨·배열·`null`·정수 백분율은 `toEqual`/`toBe`.
  F1·E1~E5·C1 픽스처는 contract 4절 코드 블록과 표에서 복사하고, 처음 쓰는 태스크에서 테스트 파일 위쪽 상수로 만든다(T1 `F1_SEGMENTS`, T3 `E4`·`E5`·`C1`, T4 나머지).
- 기존 export의 본문과 `segments.test.ts`의 기존 `it`·`describe` 블록, 기존 import 줄의 기존 이름은 바꾸지 않는다(import 목록에 새 이름 추가만 허용). 호출부 컴포넌트·e2e·백엔드·
  `package.json`·락파일 없음. `any`·`@ts-ignore` 금지. 새 의존성 없음.

## 기존 테스트 변경

없음. 기존 `segments.test.ts` 블록 4개(`checks, downsamples and labels`·`computes label shares of the classified time`·`finds the timeline end`·`describe("isSegmentList")`)는
한 글자도 바꾸지 않는다(AC-7). 호출부 테스트도 바뀌지 않는다 — 호출부를 고치지 않기 때문이다.

## 수용 기준 → 태스크

| AC | 태스크 | AC | 태스크 |
|---|---|---|---|
| AC-1 | T1 | AC-5 | T4 |
| AC-2 | T2 | AC-6 | T5 |
| AC-3 | T3 | AC-7 | T6 |
| AC-4 | T4 | | |

순서: T1 → T2 → T3 → T4 → T5 → T6. 모두 같은 두 파일이라 병렬 없음. 관문 없음.

### T1 한 시각을 덮는 라벨을 우선순위 순으로 한 번씩 돌려준다
- 담당: Codex · AC: AC-1
- 테스트: unit — `frontend/src/lib/segments.test.ts` `it("lists every label covering a moment in exclusive priority order")`
- 수정 파일: `frontend/src/lib/segments.ts`
- 메모: contract 2절 `EXCLUSIVE_PRIORITY`(`as const satisfies readonly Segment["label"][]`)와 2.1절 `labelsAt`. 기대값은 contract 4.1절 표의 `labelsAt` 열 전부(13개 시각) + 빈 목록
  `labelsAt([], 0)` → `[]` + `expect(EXCLUSIVE_PRIORITY).toEqual(["singing", "humming", "bgm", "talk"])`. 범위로 자르지 않는다(26.5 → `["singing", "humming"]`).
  `F1_SEGMENTS`는 contract 4절 코드 블록 그대로(이 태스크에서 만들고 T2~T4가 재사용).
- 커밋: `feat(frontend): list the labels covering a moment by priority`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `0135288`
- 검토(Claude, 2026-12-23): 범위 `0915d63..0135288` 커밋 하나·두 파일(`segments.ts` +8·`segments.test.ts` +31/−1), 트레일러 `Task: 103-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `EXCLUSIVE_PRIORITY`가 contract 2절 선언과 글자 그대로(`as const satisfies readonly Segment["label"][]`), `labelsAt`가 2.1절 구현 예(`filter` + `some`, `startTime ≤ time < endTime`)와 같다 — D를 받지 않아 자르지 않는다.
  테스트 이름 그대로, contract 4.1절 `labelsAt` 열 13개 시각 전부(26.5 → `["singing", "humming"]`, −1 → `[]`) + `labelsAt([], 0)` → `[]` + 우선순위 `toEqual`. 반열림 끝점(5·7·7.5 → 끝 제외, 0 → 시작 포함)과
  같은 라벨 중복(14초 talk 두 구간 → 한 번)이 표 값으로 고정된다. `F1_SEGMENTS`는 contract 4절 코드 블록과 같다(T2~T4 재사용).
  기존 export 본문·기존 `it`/`describe` 4개는 삭제·변경 줄 없음 — 유일한 −1줄은 import 목록이며 기존 이름 유지, `EXCLUSIVE_PRIORITY`·`labelsAt` 추가만(허용 범위).
  Codex 증거(`.agent-reports/103-T1.md`·`103-T1-verify.log`, gitignore 대상 확인, 검토자 재실행 아님): RED 1 failed·5 skipped — `TypeError: labelsAt is not a function`, GREEN 1 passed·5 skipped;
  VERIFY Node 22.24.0 lint·typecheck 통과, vitest 87파일 462건, 커버리지 구문·분기·함수·라인 100%(1581·1413·451·1372).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/segments.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 6 passed. 발견 없음, T2 진행 가능.

### T2 한 시각의 배타 라벨을 우선순위로 고른다
- 담당: Codex · AC: AC-2
- 테스트: unit — `frontend/src/lib/segments.test.ts` `it("picks the highest-priority label at a moment")`
- 수정 파일: `frontend/src/lib/segments.ts`
- 메모: contract 2.2절 — `labelsAt(segments, time)[0] ?? null`. 기대값은 contract 4.1절 `exclusiveLabelAt` 열 전부(13개) + `exclusiveLabelAt([], 0)` → `null` +
  배열 순서 검사 `[talk 0–10, singing 0–10]`에서 `exclusiveLabelAt(…, 5)` → `"singing"`과 `labelAt(…, 5)` → `"talk"`(기존 함수가 바뀌지 않았음을 같은 테스트에서 확인).
  `labelAt` 본문은 고치지 않는다.
- 커밋: `feat(frontend): pick the exclusive segment label at a moment`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `b19b81c`
- 검토(Claude, 2026-12-23): 범위 `48f1aab..b19b81c` 커밋 하나·두 파일(`segments.ts` +4·`segments.test.ts` +25/−1), 트레일러 `Task: 103-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `exclusiveLabelAt`가 contract 2절 시그니처·2.2절 식 `labelsAt(segments, time)[0] ?? null`과 글자 그대로 — `EXCLUSIVE_PRIORITY`를 거르는 `labelsAt` 위에 서므로 입력 순서와 무관하게 최고 우선순위를 고른다.
  테스트 이름 그대로, contract 4.1절 `exclusiveLabelAt` 열 13개 시각 전부(0·4.5·5·5.5·6.5·7·7.5·8.5·12.5·14·25.2·26.5·−1, 값 일치) + `exclusiveLabelAt([], 0)` → `null` + 배열 순서 검사
  `[talk 0–10, singing 0–10]`에서 `exclusiveLabelAt` 5 → `"singing"`·`labelAt` 5 → `"talk"`(AC-2 전부). `null` 경우 4개(5·5.5·7.5·−1)와 빈 목록이 `toBe(null)`로 고정된다.
  `talkFirst`는 기존 `segment()` 헬퍼로 만들었다(새 픽스처 상수 아님 — T1 공통 규칙 위반 아님). 기존 export 본문(`labelAt` 포함)·기존 `it`/`describe` 블록 삭제·변경 줄 없음 — 유일한 −1줄은 import 목록이며
  기존 이름 유지, `exclusiveLabelAt` 추가만(허용 범위). 호출부·e2e·`package.json` 변경 없음.
  Codex 증거(`.agent-reports/103-T2.md`·`103-T2-verify.log`, gitignore 대상 확인, 검토자 재실행 아님): RED 1 failed·6 skipped — `TypeError: exclusiveLabelAt is not a function`, GREEN 1 passed·6 skipped;
  VERIFY Node 22.24.0 lint·typecheck 통과, 커버리지 구문·분기·함수·라인 100%(1582·1415·452·1373).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/segments.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 7 passed. 발견 없음, T3 진행 가능.

### T3 겹침 없는 구간을 영상 길이로 잘라 덮인 시간과 미분류를 잰다
- 담당: Codex · AC: AC-3
- 테스트: unit — `frontend/src/lib/segments.test.ts` `it("returns null without a valid length and clips segments to the video")`
- 수정 파일: `frontend/src/lib/segments.ts`
- 메모: contract 2절 `SegmentCoverage` 타입과 2.3절 `segmentCoverage` — 1번(결측 D → `null`, `null`·0·−1·`NaN`·`Infinity` 다섯 값 모두 `F1_SEGMENTS`로 확인)과 2·5번(자르기, 미분류 = D − 덮인 시간).
  E4(`talk 12–15`, D 10)·E5(빈 목록, D 10) 기대: `durationSeconds` 10, `unionSeconds`·`exclusiveSeconds` 네 라벨 모두 0(`toEqual({ singing: 0, humming: 0, bgm: 0, talk: 0 })`),
  `unclassifiedSeconds` 10, `multiLabelSeconds` 0. C1(`singing −5–5`, `talk 8–12`, D 10 — 앞뒤 잘림·5~8 빈틈, 겹침 없음) 기대: contract 4절 C1 행(union·exclusive singing 5·talk 2,
  나머지 0, unclassified 3, multi 0, 초 값 `toBeCloseTo(x, 9)`). 스윕(2.3절 3·4번)은 이 태스크에서 넣되, 이 세 입력으로 덮이지 않는 분기(다른 라벨 2개 이상 → `multiLabelSeconds`)는
  T4로 미룬다 — 커밋마다 커버리지 100%.
- 커밋: `feat(frontend): measure segment coverage against the video length`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `bd177b6`
- 검토(Claude, 2026-12-23): 범위 `3affd86..bd177b6` 커밋 하나·두 파일(`segments.ts` +51·`segments.test.ts` +37/−1), 트레일러 `Task: 103-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `SegmentCoverage` 타입이 contract 2절 필드·순서 그대로, `segmentCoverage` 시그니처 일치. 결측 검사 `null`·`<= 0`·`!Number.isFinite` — `NaN`은 `<= 0`을 통과하고 `isFinite`에서, `-Infinity`는 `<= 0`에서 걸린다.
  2.3절 2번 자르기(`max(startTime, 0)`·`min(endTime, D)`·`b > a`일 때만 이벤트), 3번 `time`으로만 정렬, 4번 스윕: `time > prev`일 때만 칸을 재므로 같은 시각 이벤트는 모두 적용된 뒤 다음 칸을 잰다(명시적 묶음과 같은 결과),
  활성 라벨 `EXCLUSIVE_PRIORITY.filter`, 덮인 시간·union·첫 활성 라벨 exclusive 가산, 5번 `unclassified = D − 덮인 시간`. 구간마다 전체를 다시 훑지 않음(O(n log n)). 추가 export 없음(`coveredSeconds`는 지역 변수).
  `multiLabelSeconds`는 리터럴 `0` — 태스크 메모대로 다중 라벨 분기를 T4로 미룬 것이며, **T4는 이 리터럴을 누적값으로 바꾸고 `active.length > 1` 분기를 넣어야 한다**.
  테스트 이름 그대로, 결측 다섯 값(`null`·0·−1·`NaN`·`Infinity`)을 `F1_SEGMENTS`로 `toBe(null)`, E4·E5 D 10·union·exclusive `toEqual` 네 0·unclassified 10·multi 0, C1 union·exclusive singing 5·talk 2·나머지 0·unclassified 3·multi 0
  (`toBeCloseTo(x, 9)`) — contract 4절 E4·E5·C1 행과 일치, C1 손계산(0–5 singing, 5–8 빈틈, 8–10 talk) 확인. `E4`·`E5`·`C1` 상수가 contract 표 그대로 파일 위쪽에 생겼다.
  분기 커버: C1의 `time > prev` 거짓(첫 이벤트 0)·`active.length > 0` 거짓(5→8 빈틈) 모두 이 세 입력으로 지나간다.
  기존 export 본문·기존 `it`/`describe` 블록 삭제·변경 줄 없음 — 유일한 −1줄은 import 목록이며 기존 이름 유지, `segmentCoverage` 추가만. 호출부·e2e·`package.json` 변경 없음(현재 호출부 동작 불변).
  Codex 증거(`.agent-reports/103-T3.md`·`103-T3-verify.log`, gitignore 대상 확인, 검토자 재실행 아님): RED 1 failed·7 skipped — `TypeError: segmentCoverage is not a function`, GREEN 1 passed·7 skipped;
  VERIFY Node 22.24.0 lint·typecheck 통과, vitest 87파일 464건, 커버리지 구문·분기·함수·라인 100%(1610·1426·455·1398).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/segments.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 8 passed. 차단 발견 없음, T4 진행 가능.

### T4 겹친 구간을 합집합·배타·다중 라벨 시간으로 나눠 잰다
- 담당: Codex · AC: AC-4, AC-5
- 테스트: unit — `frontend/src/lib/segments.test.ts` `it("measures union, exclusive and overlapping time like the backend fixtures")`, `it("gives the same coverage whatever the segment order")`
- 수정 파일: `frontend/src/lib/segments.ts`
- 메모: contract 2.3절 경계 이벤트 스윕 3·4번을 완성한다(T3에서 미룬 다중 라벨 분기 포함) — 이벤트를 `time`으로만 정렬하고, 시각 t > `prev`일 때 칸을 먼저 잰 뒤 **같은 시각의 이벤트를 모두** 적용한다.
  구간마다 전체를 다시 훑는 O(n²) 방식 금지(검토에서 확인). 첫 테스트: contract 4절 표의 F1·E1·E2·E3 네 행 — `durationSeconds`·`unionSeconds` 네 값·`exclusiveSeconds` 네 값·
  `unclassifiedSeconds`·`multiLabelSeconds`를 `toBeCloseTo(x, 9)`; 각 입력에서 `D ≈ Σexclusive + unclassified`(9자리)와 `Σunion ≥ D − unclassified − 1e-9`.
  둘째 테스트: E6 — `[...F1_SEGMENTS].reverse()`와 인덱스 `[4, 0, 6, 2, 7, 5, 3, 1]` 순서 두 입력이 원래 순서 결과와 `toEqual`(근사 아님, contract 2.3절 순서 무관 근거).
  둘째 테스트는 첫 테스트를 통과시키는 구현이면 처음부터 통과할 수 있다(같은 커밋이라 RED는 첫 테스트로 본다).
- 커밋: `feat(frontend): split overlapping segments into union and exclusive time`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `6953675`
- 검토(Claude, 2026-12-23): 범위 `64c1e92..6953675` 커밋 하나·두 파일(`segments.ts` +3/−1·`segments.test.ts` +47), 트레일러 `Task: 103-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  T3 검토가 요구한 대로 리터럴 `multiLabelSeconds: 0`을 지역 누적값으로 바꾸고 `active.length > 1`일 때만 칸 폭을 더한다 — 2.3절 4번 "둘 이상이면 multi" 그대로. 정렬(`time`만)·`time > prev`일 때만 칸 측정·같은 시각 이벤트 전부 적용 뒤 다음 칸·
  구간마다 재탐색 없음(O(n log n))은 T3 구조 그대로이며 바뀐 줄 없음. 추가 export 없음, 기존 export 본문·기존 `it`/`describe` 변경 없음(테스트 쪽은 `E1`·`E2`·`E3` 상수와 새 `it` 둘 추가만), 호출부·e2e·`package.json` 변경 없음.
  테스트 이름 두 개 그대로. 첫 테스트는 F1·E1·E2·E3 네 행의 `durationSeconds`·union 네 값·exclusive 네 값(`EXCLUSIVE_PRIORITY` 순서 s·h·b·t로 표 열과 대응)·unclassified·multi를 `toBeCloseTo(x, 9)`, 각 입력에서
  `Σexclusive + unclassified ≈ D`(9자리)와 `Σunion ≥ D − unclassified − 1e-9` — AC-4 전부. 기대값이 contract 4절 표와 같고, 백엔드 `tests/test_segment_coverage.py`(`6dd9b61`, 읽기 전용 `git show`)의
  F1(union s 22.4·b 3·t 7, exclusive 22.4·1·0.5, unclassified 1.5, multi 6.5)·E1·E2(union·exclusive 6, unclassified 4)·E3(union s·b·t 1, exclusive s 1, multi 1) 값과도 일치(교차 언어 동등성).
  F1 손확인: multi = 6.5–7(0.5) + 10–16(6) = 6.5, talk 배타 7–7.5 = 0.5, bgm 배타 6–7 전부 1(talk보다 앞, 12–14는 singing 아래라 0), talk 10–15·14–16 같은 라벨 겹침은 union 한 번(7), 14초 bgm 끝·talk 시작 맞닿음.
  둘째 테스트는 `[...F1].reverse()`와 백엔드와 같은 인덱스 `(4, 0, 6, 2, 7, 5, 3, 1)` 순서를 원래 결과와 `toEqual`(근사 아님) — AC-5. 태스크 메모대로 첫 테스트로 RED.
  독립 탐침(검토자, 스크래치 복사본을 Node 22 `--experimental-strip-types`로 실행, 저장소 변경 없음): 0.5초 격자 무작위 입력 20000건(같은 시각 시작·끝, 같은 라벨 반복, 음수 시작·D 밖 끝 자르기, 끝 ≤ 시작, 빈 목록)에서
  반초 칸 중앙 전수 계산과 결과 객체가 키 순서까지 정확히 같고, 무작위 순서 섞기 결과도 정확히 같음 — 불일치 0.
  Codex 증거(`.agent-reports/103-T4.md`, gitignore 대상 확인, 검토자 재실행 아님): RED 1 failed(F1 multi 기대 6.5, 실제 0)·순서 불변 1 passed, GREEN 2 passed·8 skipped;
  VERIFY Node 22.24.0 lint·typecheck 통과, vitest 87파일 466건, 커버리지 구문·분기·함수·라인 100%(1613·1428·455·1400) — 분기 +2는 새 `active.length > 1` 참·거짓.
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/segments.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 10 passed. 차단 발견 없음, T5 진행 가능.

### T5 영상 길이 대비 백분율을 항목마다 따로 반올림한다
- 담당: Codex · AC: AC-6
- 테스트: unit — `frontend/src/lib/segments.test.ts` `it("rounds each share of the video length on its own")`
- 수정 파일: `frontend/src/lib/segments.ts`
- 메모: contract 2.4절 식 `Math.round(seconds / durationSeconds * 100)` 그대로(연산 순서 바꾸지 않음), 분기 없음. 기대값은 contract 4.2절 표 전부, `toBe`.
  세 등분은 `[1, 1, 1].map((s) => percentOf(s, 3))` 합 99, `(1, 8)`·`(1, 8)`·`(6, 8)` 합 101을 함께 단언해 보정이 없음을 고정한다.
- 커밋: `feat(frontend): round segment shares of the video length`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `e3ad8ab`
- 검토(Claude, 2026-12-23): 범위 `0634db8..e3ad8ab` 커밋 하나·두 파일(`segments.ts` +4·`segments.test.ts` +20/−1), 트레일러 `Task: 103-T5`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `percentOf` 본문이 contract 2.4절 식 `Math.round(seconds / durationSeconds * 100)`와 글자 그대로 — 나누기 먼저·곱하기 뒤 순서 유지, 분기·보정 없음.
  테스트 이름 그대로, contract 4.2절 표 전부 `toBe`: F1 다섯 값(88·0·4·2·6), `(0.1, 3600)` → 0, 세 등분 각 33·합 99, `[1, 1, 6]`/8 → 13·13·75·합 101 — 99·101을 보정 없이 단언한다.
  기존 export 본문·기존 `it`/`describe` 블록 삭제·변경 줄 없음 — 유일한 −1줄은 import 목록(기존 이름 유지, `percentOf` 추가).
  Codex 증거(`.agent-reports/103-T5.md`, gitignore 대상 확인, 검토자 재실행 아님): RED 1 failed·10 skipped — `TypeError: percentOf is not a function`, GREEN 1 passed·10 skipped;
  VERIFY Node 22.24.0 lint·typecheck 통과, vitest 87파일 467건, 커버리지 구문·분기·함수·라인 100%(1614·1428·456·1401) — 분기 변화 없음(분기 없는 함수).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/segments.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 11 passed. 발견 없음, T6 진행 가능.

### T6 검증 — 추가만 했고 기존 동작이 그대로인지 확인한다
- 담당: Claude · AC: AC-7
- 테스트: unit(전체) — T1~T5 VERIFY 증거 + `git diff 663b032..HEAD -- frontend/src/lib/segments.test.ts`에서 기존 블록 4개의 삭제·변경 줄 0,
  `git diff --stat 663b032..HEAD`가 `frontend/src/lib/segments.ts`·`frontend/src/lib/segments.test.ts`·`specs/103-segment-coverage-frontend/`만,
  `scripts/agent_scope.py --range 663b032..HEAD` 통과.
- 수정 파일: `specs/103-segment-coverage-frontend/spec.md`(검증 기록·status Done), `specs/103-segment-coverage-frontend/tasks.md`(체크·검토 기록)
- 메모: spec-verify. 프런트만 바뀌므로 test-pipeline "바꾼 스택만"(프런트 lint·typecheck·vitest 커버리지 100%·build). UI가 바뀌지 않으므로 브라우저 확인과 Playwright는 하지 않는다
  (호출부 0줄 변경을 diff로 확인). contract 2절 시그니처·4절 값을 코드와 대조한다. `specs/README.md` 행 추가는 통합 때 총괄에게 넘긴다.
- 커밋: `docs(spec): verify 103 segment coverage helpers`
- [x] 검증  - [x] COMMIT
- 검증(Claude, 2026-12-23): 범위 `663b032..f13d1a1`, Node 22.24.0·`corepack pnpm@10.30.1` 오프라인. lint·typecheck exit 0, vitest(`--pool forks --maxWorkers 2`) 87파일 467건 통과·커버리지 구문·분기·함수·라인 100%(1614·1428·456·1401), build exit 0.
  `segments.test.ts` verbose 11 passed(새 `it` 6개 이름 일치·기존 블록 통과). `git diff --stat` 두 소스 파일 + `specs/103-*`뿐, 테스트 삭제 줄은 import 2줄(기존 이름 유지)뿐, `segments.ts` 삭제 줄 0,
  호출부·e2e·`package.json`·락파일 0파일, `agent_scope.py --range 663b032..HEAD` exit 0. contract 2절 시그니처·4절 픽스처·기대값이 코드·테스트와 같다. Playwright·브라우저는 화면 변경 0이라 실행하지 않음. 상세는 spec.md 검증 기록.
