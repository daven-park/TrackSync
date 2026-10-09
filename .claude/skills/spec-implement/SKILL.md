---
name: spec-implement
description: Stage 3 of setlister's SDD flow. Implements a Planned spec task by task with strict TDD — write the test, confirm RED, minimal GREEN, refactor, run checks, commit — one commit per task, ticking tasks.md as it goes and stopping to replan when a prerequisite or contract change appears. Use to build a spec's tasks; normally invoked by the sdd skill.
---

# 3단계 — 기능 구현

입력: status `Planned` 또는 `In Progress`인 스펙. 끝나면 모든 태스크가 체크되고 커밋돼 있다.
기준: [CONTRIBUTING.md](../../../CONTRIBUTING.md) 5.1(TDD 절차)·5.2(티어)·5.3(100% 커버리지)·6장(커밋).

## 시작

- status가 `Planned`면 `In Progress`로 바꾸고 specs/README.md 현황도 갱신한다 — 첫 태스크 커밋에 함께 넣는다.
- tasks.md에서 위에서부터 **체크 안 된 첫 태스크**를 잡는다. 한 번에 하나씩만.

## 태스크마다

1. **테스트 작성** — tasks.md의 테스트 위치·이름 그대로. 파일 최상단 티어 마커(백엔드). 기대값은 contract.md에서
   가져온다 (필드 이름, 상태 코드, 문구를 그대로 복사).
2. **RED** — 그 테스트만 실행해서 실패를 눈으로 확인한다.
   - 백엔드 `uv run pytest <파일>::<함수> -v --no-cov`, 프론트 `pnpm --dir frontend exec vitest run <파일> -t "<이름>"`.
   - 실패 이유가 "동작이 아직 없어서"여야 한다 (새 모듈이면 import 실패도 해당). 오타·설정 문제면 고치고 다시.
   - **확인 테스트**(`유형: 확인 테스트`)가 처음부터 통과하면: RED 칸에 `N/A (T<n>에서 구현)`라고 적고 넘어간다.
   - 확인 테스트가 아닌데 처음부터 통과하면 멈춘다 — 테스트가 틀렸거나 동작이 이미 있다. 원인을 찾고, 동작이
     이미 있다면 tasks.md에 그 사실을 적고 확인 테스트로 바꾼다.
3. **GREEN** — 테스트를 통과시키는 최소 구현. 계약의 시그니처·필드·문구·상태 코드를 그대로 쓴다.
4. **리팩터링** (필요할 때만) — 테스트를 그린으로 유지한 채.
5. **VERIFY** (태스크 단위)
   - 그 테스트 파일 전체 통과.
   - 백엔드를 건드렸으면: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (100% 게이트).
   - 프론트를 건드렸으면: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`.
   - e2e 태스크면 그 e2e 파일도 실행: `uv run pytest -m e2e <파일> -v` 또는 `pnpm --dir frontend test:e2e <파일>`.
   - 커버리지가 100% 미만이면 **이 태스크의 동작 범위 안에서** 테스트를 보탠다 (CONTRIBUTING.md 5.3의 예외 규칙만 허용).
6. **COMMIT**
   - tasks.md의 체크박스 4개를 체크한다 (RED가 N/A면 그 표기를 남긴다).
   - 이 태스크에서 바꾼 파일만 이름으로 `git add` (`git add -A`/`.` 금지). `git status`로 확인.
   - 메시지는 태스크의 "커밋" 줄 그대로 + 시스템이 지정한 attribution 줄.
   - pre-commit 훅이 실패하면 원인을 고치고 **새로** 커밋한다 (`--no-verify`·`--amend` 금지).
   - 커밋 해시를 기록해 둔다 (최종 보고용).

## 멈춤 규칙

- **선행 작업이 필요하다고 드러나면**: 지금 태스크를 멈추고, tasks.md에 새 태스크를 현재 태스크 **앞에** 추가한다
  (AC 연결 포함, 연결할 AC가 없으면 spec-define 확인 모드로 AC부터 추가). 그것부터 이 절차로 끝내고(커밋) 돌아온다.
- **계약과 다르게 만들고 싶어지면**: 구현을 바꾸지 말고 계약을 먼저 고친다 — spec-define(확인 모드)로 contract.md·
  spec.md를 갱신하고 커밋한 뒤 계속. 사용자 결정이 필요하면 묻는다.
- **범위 밖 문제를 발견하면**: 고치지 않는다. 메모해서 최종 보고에 넣고, 필요하면 별도 작업으로 제안한다.
- 같은 태스크에서 GREEN을 세 번 시도해도 안 되면 멈추고 보고한다.

## 보고

태스크마다 한 줄: `T<n> <제목> — RED: <실패 요약 또는 N/A> / GREEN / <커밋 해시>`. 마지막에 발견한 범위 밖 문제.
