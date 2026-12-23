# 107 태스크 — 대체된 구간 헬퍼 삭제

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).

공통
- **구현은 Codex**(codex-relay). 커밋 트레일러 `Task: 107-T<n>` + `Co-Authored-By: Codex <noreply@openai.com>`.
- 파일은 둘뿐이다: 소스 `frontend/src/lib/segments.ts`, 테스트 `frontend/src/lib/segments.test.ts`.
- VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (Node 22, 커버리지 구문·분기·함수·라인 100%).
  Windows에서는 `--pool forks --maxWorkers 2`(threads는 기존 TZ 테스트가 깨진다). 설치·네트워크·포트·실서비스·e2e 없음.
- 지울 줄·고칠 줄은 [contract.md](contract.md) 1·2절 표 그대로다. 표 밖 줄은 `+`·`-` 0. 새 `it`·`expect`·픽스처·export 없음. `any`·`@ts-ignore` 금지. 새 의존성 없음.

## 기존 테스트 변경

계획된 것만(contract 2절): `segments.test.ts`의 import 2줄에서 `labelAt`·`segmentShares` 제거, `labelAt` 단언 11줄(65-74·177)과 `segmentShares` 단언 8줄(93-100) 삭제,
`it("computes label shares of the classified time")` 이름을 `it("keeps one legend name and color per label")`로. 다른 블록·호출부 테스트·e2e 0줄.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1·AC-2·AC-3·AC-4 | T1 |
| AC-5 | T2 |

순서: T1 → T2. 관문 없음(화면 변경 0, 브라우저·Playwright 없음).

### T1 겹침을 모르는 첫 구간 라벨·구간 합 비율 헬퍼를 지운다
- 담당: Codex · AC: AC-1, AC-2, AC-3, AC-4
- 테스트: unit — `frontend/src/lib/segments.test.ts` 기존 블록에서 contract 2절 줄만 삭제·이름 변경
- 수정 파일: `frontend/src/lib/segments.ts`
- 메모: 삭제라 실패하는 새 테스트가 없다. RED·GREEN은 contract 3절 두 단계 실행으로 대신한다(중간 상태 커밋 없음).
  ① RED — contract 2절만 적용, `segments.ts` 그대로 두고 커버리지 실행: 테스트 전부 통과·임계 실패·미달 줄이 `segments.ts` 38-57 안에만 있음을 출력 그대로 기록.
  ② GREEN — contract 1절 적용(38-58 삭제, `SEGMENT_LABELS`·`isRecord` import는 남김) 뒤 VERIFY: typecheck 통과, 커버리지 100%, 테스트 수가 ①과 같음.
  ③ `git grep -nwE 'labelAt|segmentShares|SegmentShares' -- frontend` 0건, `git diff --stat`이 두 파일뿐.
  DONE 보고(`.agent-reports/107-T1.md`)에 ①의 커버리지 미달 표(파일·줄), ②의 통과 수·커버리지 네 수치, ③의 출력을 붙인다.
- 커밋: `refactor(frontend): drop the replaced first-match label and share helpers`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 삭제 범위·대체 함수 보존을 검증하고 107을 닫는다
- 담당: Claude · AC: AC-5 (+ AC-1~4 재확인)
- 테스트: 검토 — `scripts/agent_scope.py --range 7cb8c02..HEAD`, `git diff 7cb8c02 -- frontend`를 contract 1·2절 표와 줄 단위 대조
- 메모: `segments.ts` diff가 `-` 줄만·38-58 안인지, 103 대체 6개 본문 0줄인지, 테스트 diff가 contract 2절 표와 정확히 같은지(103 블록 6개는 177줄 외 0줄) 본다.
  Codex의 ①RED 기록에서 미달 줄이 38-57 밖에 있으면 다른 호출 경로가 있다는 뜻이므로 되돌리고 재설계한다.
  게이트(총괄이 허락한 환경에서만): 프런트 lint·typecheck·vitest 커버리지 100%·build. 화면 변경 0이므로 Playwright·브라우저 대조는 하지 않는다(사유를 검증 기록에 적는다).
  통과하면 spec.md에 검증 기록을 적고 상태 Done. `specs/README.md` 현황 행은 총괄.
- [x] 검증  - [x] Done 기록
