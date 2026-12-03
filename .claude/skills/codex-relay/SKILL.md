---
name: codex-relay
description: setlister's default way to build a spec — Claude designs (plan, UI/UX, spec.md, contract.md, tasks.md), hands each implementation task to Codex (gpt-6.1-sol, medium) one at a time, reviews each DONE report, then hands over the next task, and finishes with spec-verify and the next spec's design. Use whenever the user asks to build, continue or "진행" a spec or feature in this project ("076 진행해줘", "codex로 진행해줘", "다음 스펙 진행해줘"), or says Codex finished a task.
---

# Codex 릴레이 — 설계는 Claude, 구현은 Codex

역할 경계는 고정이다.

| Claude (이 세션) | Codex (하위 에이전트) |
|---|---|
| 기획·UI/UX·설계, spec.md·contract.md·tasks.md, PRD·ERD·계약·DESIGN.md, `담당: Claude` 태스크(문서와 묶인 변경), 검토, spec-verify, 다음 스펙 설계 | `담당: Codex` 태스크 **하나씩**: 테스트·코드·설정 구현 → 검증 명령 → 커밋 → `.agent-reports/<NNN>-T<n>.md` |

Codex 쪽 규칙은 [AGENTS.md](../../../AGENTS.md) "구현자 규칙"에 있다(Codex가 자동으로 읽는다). 범위 밖 변경은 commit-msg 훅
`scripts/agent_scope.py`가 막고, Claude는 검토 때 같은 스크립트를 `--range`로 다시 돌린다. 이 스킬이 sdd 스킬의 3단계(구현)를 대신한다.
1·2·4단계는 sdd와 같은 스킬(spec-define → spec-tasks → spec-verify)을 쓴다.

## 0. 준비 (체크아웃마다 한 번)

- `ls "$(git rev-parse --git-common-dir)/hooks/commit-msg"`와 `~/.codex/config.toml`에 이 체크아웃 경로의 `trust_level`이 있는지 본다.
  없으면 멈추고 사용자에게 **`! scripts/codex_setup.sh`** 를 실행해 달라고 한다(Codex 샌드박스를 푸는 설정이라 Claude가 직접 돌리지 않는다).
- Codex는 **이 체크아웃(같은 워크트리)**에서 일한다. 릴레이 중 Claude는 Codex가 일하는 동안 파일을 고치지 않는다(순서대로 주고받는다).
- `orca` CLI가 필요하다(`orca-cli` 스킬). Codex 터미널 핸들은 `.agent-reports/codex-terminal`에 저장된다.

## 1. 설계 (Claude)

1. sdd 스킬 0절대로 대상 스펙을 정한다(ML 보류·의존 스펙 확인 포함).
2. **spec-define** → **spec-tasks** 를 Skill 도구로 호출한다. spec-tasks는 Codex 인계용 필드(아래 "인계 가능한 태스크")를 반드시 채운다.
3. 미결 사항은 AskUserQuestion으로 정한다. Codex는 질문할 수 없으므로 **결정은 모두 이 단계에서 끝낸다.**
4. 관문(sdd 1→2, 2→3)을 확인하고 문서 커밋이 끝나 작업 트리가 깨끗한지 본다.

### 인계 가능한 태스크 (spec-tasks가 지킬 것)

각 태스크는 Codex가 다른 문서를 해석하지 않고도 끝낼 수 있어야 한다.
- `담당: Codex` 또는 `담당: Claude`. 문서(`*.md`, `docs/`, `specs/`)를 바꾸는 태스크는 Claude다. 문서 사본을 검사하는 테스트처럼 코드와 문서가 같은 커밋에 묶이면,
  Claude 태스크로 두고 순서를 정한다(예: Codex가 코드 + 테스트를 넣고 그 커밋에서 문서 사본 테스트가 깨지면 안 되므로, 사본 검사 테스트 변경은 Claude 태스크에 넣는다).
- `테스트:`·`수정 파일:`에 **저장소 루트 기준 전체 경로**(글롭 금지). 훅은 이 두 줄의 경로만 허용한다. 새 파일도 경로를 적는다.
- `테스트:`에 테스트 함수/`it` 이름, 기대값의 출처(contract.md 절 이름).
- `메모:`에 Codex가 헷갈릴 만한 것: 따라 할 기존 코드 위치, mock·monkeypatch 경로, 바꾸면 안 되는 role·문구, 새 의존성(이름·버전·이유).
- 맨 위 "공통"에 VERIFY 명령과 Node/uv 주의.
- 태스크 하나 = 커밋 하나 = 소스 1~2개(CONTRIBUTING.md 5.1). Codex 중간 실패를 줄이려고 크게 묶지 않는다.

## 2. 릴레이 (태스크마다 반복)

시작 커밋을 기록한다: `BASE=$(git rev-parse HEAD)`.

1. **다음 태스크 고르기** — tasks.md 위에서부터, 아직 `git log --format=%B $BASE..HEAD`에 `Task: <NNN>-T<n>` 트레일러가 없는 첫 태스크
   (Claude 태스크면 커밋 메시지 제목으로 확인).
   - `담당: Claude`면 Claude가 spec-implement 절차(TDD·커밋)로 직접 하고 다음으로.
2. **인계** — `scripts/codex_task.sh <NNN> T<n>` (필요하면 `--note "…"`). 출력의 `wait` 명령을
   **`run_in_background: true`**로 실행해 Codex가 끝날 때까지 기다린다(알림이 오면 계속). 프롬프트가 안 들어갔다는 경고가 나오면 출력의 안내대로 처리한다.
3. **결과 읽기** — `.agent-reports/<NNN>-T<n>.md`와 `orca terminal read --terminal <handle> --screen --json`의 마지막 줄(`DONE`/`STOPPED`).
4. **검토 (DONE일 때)** — 하나라도 어긋나면 6번.
   - `git status --short`가 깨끗하다. 새 커밋이 이 태스크 것뿐이다(`git log --oneline <직전 HEAD>..HEAD`).
   - `python3 scripts/agent_scope.py --range <직전 HEAD>..HEAD` 통과.
   - `git show` 로 diff를 읽고 contract.md·태스크 메모와 대조한다(값·문구·role·클래스·시그니처, 범위 밖 리팩터링 없음, `any`·`# type: ignore` 없음).
   - 그 태스크의 테스트가 실제로 AC를 검증하는지(기대값을 계약에서 복사했는지, 너무 느슨하지 않은지).
   - 태스크의 VERIFY 명령을 Claude가 직접 한 번 돌린다(커버리지 100% 포함).
5. **통과** — 다음 태스크로(1번). 체크박스는 4절에서 한 번에 체크한다.
6. **고칠 것이 있으면** — `scripts/codex_task.sh <NNN> T<n> --fix "<구체적으로 무엇을, 어느 파일에서, 계약의 어느 값으로>"`. 같은 태스크에서 두 번 고쳐도 안 되면 멈추고 사용자에게 보고한다.
7. **STOPPED** — 보고서의 이유를 읽는다.
   - 문서·태스크가 틀렸거나 모자라면: Claude가 spec-define/spec-tasks 확인 모드로 고쳐 `docs(spec): update <NNN> …` 커밋 → 같은 태스크를 다시 인계.
   - 제품 결정이 필요하면 AskUserQuestion. 환경 문제(포트·디스크·DB 행)면 사용자에게 보고하고 멈춘다.

## 3. 사용자가 "Codex 끝났어"라고 할 때

알림 없이 사용자가 완료를 전한 경우도 2절 3번(결과 읽기)부터 이어서 한다. `.agent-reports/codex-terminal`과 최신 보고서로 어느 태스크였는지 찾는다.

## 4. 마무리 (Claude)

1. 모든 태스크가 커밋되면 tasks.md 체크박스를 커밋 기록대로 체크하고(RED N/A 표기는 보고서에서 옮긴다) status를 `In Progress`로,
   `docs(spec): record <NNN> implementation` 커밋. (sdd 3→4 관문)
2. **전체 테스트** — test-pipeline 스킬 순서대로 백엔드·프론트·e2e를 Claude가 직접 돌린다. 실패하면 원인 태스크를 찾아 `--fix`로 Codex에게 돌려보낸다.
3. **설계 대조 점검 (필수, 테스트가 모두 통과한 뒤)** — 테스트 통과는 "설계대로 만들었다"의 증거가 아니다. Claude가 설계자로서 결과물을 설계 문서와 하나씩 맞춰 본다.
   - **계약 대조**: contract.md의 항목(API 필드·상태 코드·에러 본문, 화면 상태·문구·role, 토큰·클래스·컴포넌트 규칙, 내부 시그니처)을 표로 펼치고,
     각 항목을 구현 위치(`파일:줄`)와 대조해 `일치 / 다름 / 없음`을 적는다. 계약에 없는데 생긴 동작·UI도 `추가됨`으로 적는다.
   - **요구사항·AC 대조**: spec.md의 R·AC마다 그것을 실제로 검증하는 테스트가 기대값을 계약에서 복사했는지, 너무 느슨하지 않은지 본다.
   - **화면 대조 (UI 스펙)**: 앱을 띄워(run 스킬 또는 Playwright) 라이트·다크·375px로 캡처하고 계약의 화면별 표와, 시안이 있으면 시안 PNG와 나란히 비교한다.
     구조·순서·빠진 요소·문구를 본다(색은 계약 기준).
   - **품질**: 범위 밖 변경, 중복 코드(이미 있는 helper를 다시 만듦), `any`·`# type: ignore`, 설계 원칙(CONTRIBUTING.md 3.1) 위반.
   - 어긋남이 있으면 원인에 따라: 구현이 틀림 → 해당 태스크에 `--fix`(또는 보완 태스크를 tasks.md에 추가하고 인계), 설계가 틀림·모자람 → 문서를 먼저 고치고(`docs(spec): update`) 필요한 태스크를 인계.
     고친 뒤 2번(전체 테스트)과 이 점검을 다시 한다. 같은 항목이 두 번 고쳐도 안 맞으면 멈추고 사용자에게 보고한다.
   - 점검 표는 spec-verify의 "계약 대조"·검증 기록에 그대로 옮긴다.
4. **spec-verify** 를 Skill 도구로 호출한다(검증 기록, Done, README). 2·3번에서 이미 돌린 결과는 다시 확인만 한다.
5. 보고(한국어): 스펙·단계별 한 줄, 태스크별 `T<n> — 담당 / RED / 해시 / 검토 결과(고친 횟수)`, 최종 수치 원문,
   **설계 대조 점검 표 요약(일치 N / 고친 것 / 남은 차이와 이유)**, 범위 밖 발견, `git status`.
6. **다음 작업 설계** — specs/README.md "다음 차례"의 스펙으로 1절을 바로 시작한다. 미결 사항이 생기면 그때 묻는다.
   ML 보류·결제처럼 사용자 결정이 막고 있으면 멈추고 무엇을 정해야 하는지 보고한다.

## 하지 않는 것

- Claude가 `담당: Codex` 태스크의 코드를 대신 쓰지 않는다(검토 피드백으로 Codex가 고친다). 하네스나 Codex 쪽 문제로 막혀 사용자가 허락했을 때만 예외.
- Codex에게 문서·tasks.md를 고치게 하지 않는다. 여러 태스크를 한 프롬프트로 묶어 넘기지 않는다.
- push·PR 같은 외부 작업은 사용자가 따로 요청할 때만.
- `~/.codex/config.toml`을 Claude가 직접 바꾸지 않는다(`codex_setup.sh`는 사용자가 실행).
