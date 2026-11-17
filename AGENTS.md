# setlister (서비스명 TrackSync) — 에이전트 런북

이 파일은 Codex 같은 외부 코딩 에이전트가 **아무것도 다시 설명받지 않고** 스펙 작업을 끝내기 위한 고정 지침이다.
Claude Code는 같은 내용을 [CLAUDE.md](CLAUDE.md)와 `.claude/skills/`에서 읽는다. 두 쪽이 어긋나면 이 파일을 고친다.

**지금 브랜치에서 할 일**: [specs/README.md](specs/README.md)의 "다음 차례" 줄이 가리키는 스펙에 `HANDOFF.md`가 있으면 그 파일의 목표·멈출 지점이 이 파일보다 우선한다.

## 프로젝트 규칙 (CLAUDE.md와 같음)

- 기능 작업(스펙 번호, "진행해줘", 새 기능)은 **SDD 흐름**으로 처리한다: 스펙 정의 → 태스크 정의 → 구현 → 검증.
  단계를 건너뛰지 않는다. 흐름의 기준 문서는 [specs/README.md](specs/README.md)와 [.claude/skills/sdd/SKILL.md](.claude/skills/sdd/SKILL.md).
- [specs/README.md](specs/README.md)의 **ML 보류**(019~021)는 자동으로 구현하지 않는다 — 모델·데이터 결정이 먼저다.
- 기준 문서: [docs/prd.md](docs/prd.md), [docs/erd.md](docs/erd.md), [docs/contracts/](docs/contracts/README.md), [specs/](specs/README.md).
  구현이 문서와 다르면 **문서를 먼저 고친다**.
- 개발 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md) — TDD, 테스트 티어(5.2), 태스크 1개 = 커밋 1개(5.1).
- **커버리지 100%**(백엔드 라인·브랜치, 프론트엔드 라인·브랜치·함수·구문)를 유지한 채로만 커밋한다 (5.3).
- 설계는 CONTRIBUTING.md **3.1** — 객체 지향·SOLID, ML 모델은 Protocol 뒤, 도메인은 `setlister.api`에 의존하지 않음,
  **`Any`·맨 컬렉션·`# type: ignore` 금지**(TS는 `any`·`@ts-ignore` 금지). 구현이 하나뿐인 추상화는 만들지 않는다.
- 프론트엔드 하위 규칙은 [frontend/AGENTS.md](frontend/AGENTS.md).

## SDD 실행 (Codex용 절차)

Codex에는 Claude의 Skill 도구가 없다. 스킬 파일을 **직접 읽고 체크리스트처럼 그대로 수행**한다.

1. `specs/README.md`와 `specs/<NNN>-*/{spec.md,contract.md,tasks.md}`를 읽는다. `spec.md` frontmatter의 `status`로 시작 단계를 정한다
   (`.claude/skills/sdd/SKILL.md`의 표: Ready → 2단계부터, Planned → 3단계부터, In Progress → 체크 안 된 태스크부터).
2. 단계마다 해당 스킬 파일을 읽고 그 절차와 완료 기준을 따른다:
   `.claude/skills/spec-tasks/SKILL.md` → `.claude/skills/spec-implement/SKILL.md` → `.claude/skills/spec-verify/SKILL.md`.
   검증 명령의 고정 순서는 `.claude/skills/test-pipeline/SKILL.md`.
3. `.claude/skills/sdd/SKILL.md`의 **"실행 규칙"** 절(커밋·환경·데이터·비밀·화면 확인·보고)을 그대로 지킨다. 아래는 Codex에서 자주 틀리는 것만 다시 적는다.
4. **아무도 터미널을 보고 있지 않다.** 질문하지 말고 아래 "멈추는 조건"이 아니면 끝까지 진행한다. 결정이 필요하면 스펙·DESIGN.md·CONTRIBUTING.md에서
   근거를 찾아 스스로 정하고 보고서의 "내가 내린 결정"에 적는다.

### 커밋

- 로컬 커밋만. **push·PR·원격 이슈 금지** (사용자가 따로 한다).
- 파일 이름으로 스테이징 (`git add -A`·`git add .` 금지). 커밋 전 `git status`로 다른 변경이 섞이지 않았는지 본다.
- `--no-verify`·`--amend`·`git reset`으로 커밋 이동·rebase·`git stash` 금지. 훅이 실패하면 고쳐서 **새** 커밋.
- 메시지는 tasks.md의 "커밋" 줄 그대로 + 마지막 줄 `Co-Authored-By: Codex <noreply@openai.com>`. 커밋 직후 `git log -1 --format=%B`로 확인한다.
- 이 체크아웃은 git worktree다. `.git`은 파일(링크)이고 메인 저장소는 `/Users/buschanny/toy/setlister`다. 그쪽 작업 트리는 건드리지 않는다.

### 환경

- 백엔드: `uv sync`(dev·ml 그룹 포함) 후 `uv run …`. **새 venv를 따로 만들거나 `uv cache prune/clean`을 돌리지 않는다**(다른 세션이 캐시를 쓰고 있다).
  무거운 패키지를 넣기 전에 `df -h /`로 **디스크 여유 500MB 이상**을 확인하고, 아래로 내려가면 멈추고 보고한다.
- 프론트엔드는 Node 22가 필요하다. `node --version`이 22가 아니면 pnpm·node·npx 명령과 node 훅이 도는 `git commit` 앞에
  `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`를 붙인다. `pnpm --dir frontend install --frozen-lockfile`로 설치한다.
- 명령은 포그라운드로 돌린다. 한 명령이 10분을 넘길 것 같으면 쪼갠다(영상별·청크별 재개 가능하게).
- e2e 전: 8000·3000 포트가 비어 있어야 한다(`lsof -i :8000 -i :3000`). 다른 세션이 쓰고 있으면 기다리고, 내가 띄우지 않은 서버는 끄지 않는다.
  내가 띄운 서버는 끝나면 끈다.
- 백엔드 e2e 전: `sqlite3 data/setlister.db "select id,status from sources;"`에 끝나지 않은 행이 있으면 멈추고 보고한다.
- **zsh에서 셸 변수 이름 `status`는 읽기 전용이다.** e2e 잠금 스크립트 등에서 종료 코드를 담을 땐 `rc`를 쓴다 (이걸로 세 에이전트가 한 번씩 죽었다).
- 테스트는 실제 `data/`를 건드리지 않는다(`isolated_data_root`, 임시 DB, e2e는 `data/e2e.db`·`data/e2e-sources`). 비밀을 파일에 쓰지 않고 `.env`를 읽거나 출력하지 않는다.

### 멈추는 조건 (보고서에 적고 끝낸다)

- spec.md의 "미결 사항"이 `없음`이 아니다. 또는 구현 중 **제품 결정**(사용자만 정할 수 있는 것)이 필요해졌다.
- 의존 스펙이 Done이 아니다. ML 보류 번호다.
- spec-verify가 실패를 두 번 고치고도 통과하지 못한다.
- 스펙 범위를 넘는 변경이 필요하다(새 스펙 제안).
- 디스크 여유 500MB 미만, 포트 점유 해소 안 됨, DB에 끝나지 않은 작업 행.

### 보고

끝났거나 멈췄으면 `.agent-reports/<NNN>.md`(gitignore됨)에 한국어로 쓴다. 내용은 sdd/SKILL.md "보고" 네 항목 + 아래:
1. 스펙 번호·제목, 단계별 결과 한 줄씩
2. 이번 흐름의 커밋 목록 (`git log --oneline <시작 커밋>..HEAD`)
3. 최종 검증 수치 (`N passed`, 커버리지 — CONTRIBUTING.md 5.5 형식 원문)
4. specs/README.md 기준 다음 차례 스펙
5. 태스크별 `T<n> — RED / GREEN / 해시`, AC → 테스트 → 결과 표
6. 내가 내린 결정, 범위 밖 발견, 확인 못 한 것과 이유, `git status` 깨끗함 확인

보고서를 쓴 뒤 터미널에 `DONE <NNN>` 또는 `STOPPED <NNN>: <한 줄 이유>`를 마지막 줄로 출력한다.

## 스펙 작업을 Codex에 맡기는 쪽(사람·Claude)이 할 일

`scripts/codex_spec.sh <NNN>` 한 줄이 Orca 워크트리 생성 → Codex 신뢰 설정 → Codex 실행까지 한다. 프롬프트는 이 파일을 가리키는 두 줄이면 된다.
스펙마다 다른 사항(캐시 위치, 외부 자원)만 `--note "…"`로 덧붙인다.
