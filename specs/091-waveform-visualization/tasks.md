# 091 태스크 — 1단계 집계 계산

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).
UI·D 연동·Dev 비교 태스크(초안 T4~T16)는 [FOLLOWUP.md](FOLLOWUP.md)에 보존했고 여기서 인계하지 않는다.

공통
- **구현은 Codex**(codex-relay). 세 태스크 모두 새 파일 `frontend/src/lib/waveform.ts`와 그 테스트만 바꾼다. 아무 화면도 이 파일을 import하지 않는다.
- VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (커버리지 100%: 구문·분기·함수·라인). Node 22 필요(`node --version`).
- 값·이름은 [contract.md](contract.md) 1·2절에서 **그대로 복사**. 부동소수 `toBeCloseTo(x, 4)`. TS `any`·`@ts-ignore` 금지. 새 의존성 없음.
- `frontend/src/lib/segments.ts`(D 소유)는 고치지 않는다. 백엔드·e2e 없음.

## 기존 테스트 변경
없음.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |

## 태스크

### T1 1초 값을 막대 값으로 집계한다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — `frontend/src/lib/waveform.test.ts`
  - `it("aggregates seconds into bars by max, median, p95 and rms")` — contract.md 2절 표의 `V` 네 줄
  - `it("keeps missing seconds as null and never makes more bars than seconds")` — 2절 표의 `V.slice(0, 6)`·`[0, null, 50, 50]`·`[null, null, 50, 50]`·`(V, 2, 5, 10)`·`[0, 0]`·`(V, 3, 3, 4)`·`percentile` 네 줄
- 수정 파일: `frontend/src/lib/waveform.ts` (새 파일)
- 메모: 이 태스크의 export는 `BarMethod`·`Loudness`·`percentile`·`aggregateBars`. 칸 나누기는 `frontend/src/lib/segments.ts:31-36` `downsampleMax`의 `Math.floor(i * count / n)` 방식과 같다(그 함수는 고치지 않는다).
  RMS는 contract 1절 공식 그대로이고 주석에 "저장값 기준 에너지 평균"이라고 쓴다("정확한 RMS" 금지). 최댓값은 반복문으로. 반올림하지 않는다.
- 커밋: `feat(frontend): aggregate loudness seconds into bars`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 원본과 방식별 막대 값의 분포를 비교한다
- 담당: Codex
- AC: AC-3
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("compares the raw and bar distributions for each method")` — 2절 표의 `compareAggregations` 다섯 줄
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: `Distribution`·`compareAggregations`. 막대 범위는 `0 ~ loudness.length`. 결측(`null`)은 분포에서 뺀다. T1의 `percentile`·`aggregateBars`를 재사용한다.
- 커밋: `feat(frontend): compare loudness bar distributions`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 막대 값을 방송 P5~P95로 상대 정규화한다
- 담당: Codex
- AC: AC-4
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("stretches bar heights between the broadcast p5 and p95")` — 2절 표의 `normalizeRelative` 두 줄과 입력 배열 불변
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: 새 배열을 돌려준다. 표시 기본값 상수(`DISPLAY_METHOD` 등)는 2단계 UI 계약이라 이 태스크에서 만들지 않는다.
- 커밋: `feat(frontend): normalize loudness bars to the broadcast range`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

커밋: T1 `45ca189` · T2 `632c339` · T3 `d032a9a` (각각 `Task: 091-T<n>` + Codex 트레일러, 바뀐 파일은 `frontend/src/lib/waveform.ts`·`waveform.test.ts`뿐).

검증: 2026-12-23 HEAD `c39a09d` 고정 순서 전체 통과(vitest 405 passed·커버리지 100%, build, Playwright 42 passed) — spec.md "검증 완료" 참고. 091 Done.
