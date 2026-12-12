# setlister (서비스명 TrackSync) — 구현 에이전트 런북

이 파일은 Codex 같은 외부 코딩 에이전트가 읽는 **고정 지침**이다. 이 저장소에서 외부 에이전트의 역할은 하나다:
**Claude가 설계해 넘긴 태스크 하나를 TDD로 구현하고 커밋한 뒤 보고한다.** 기획·설계·문서는 Claude가 한다.

| 누가 | 하는 일 |
|---|---|
| Claude (설계) | 기획, UI/UX, 스펙 정의(spec.md·contract.md), 태스크 정의(tasks.md), PRD·ERD·계약·DESIGN.md, 검토, 최종 검증·검증 기록, 다음 작업 설계 |
| Codex (구현) | 넘겨받은 **태스크 하나**의 테스트·코드·설정 구현, 그 태스크의 검증 명령 실행, 커밋 1개(검토 뒤 고칠 땐 새 커밋), `.agent-reports/` 보고 |

흐름 전체는 [.claude/skills/codex-relay/SKILL.md](.claude/skills/codex-relay/SKILL.md)가 정한다(Claude 쪽 절차). 이 파일은 구현자 쪽 규칙만 다룬다.

## 구현자 규칙

### 0. 범위 — 가장 중요하다

- 프롬프트가 지목한 **`specs/<NNN>-*/tasks.md`의 `### T<n>` 하나만** 구현한다. 다른 태스크는 끝나도 시작하지 않는다.
- 바꿀 수 있는 파일은 그 태스크의 **`테스트:`와 `수정 파일:` 줄에 적힌 경로뿐**이다(그 목록의 `package.json`·`pyproject.toml` 옆 락파일 포함).
- **문서는 절대 고치지 않는다**: 모든 `*.md`(tasks.md 체크박스 포함), `specs/`, `docs/`, `.claude/`, `AGENTS.md`, `CLAUDE.md`, `DESIGN.md`,
  하네스(`.pre-commit-config.yaml`, `scripts/agent_scope.py`, `scripts/codex_*.sh`). 진행 표시는 Claude가 커밋을 보고 한다.
- 이 규칙은 commit-msg 훅(`scripts/agent_scope.py`)이 기계로 막는다. 훅에 막히면 우회하지 말고(`--no-verify` 금지) 범위 밖 변경을 되돌리거나 STOPPED로 보고한다.
- 문서와 코드가 다르거나, 태스크대로 하면 테스트가 깨지거나, 목록에 없는 파일을 꼭 고쳐야 하면: **스스로 문서를 고치거나 범위를 넓히지 않는다.** 멈추고 보고한다(5절).

### 1. 읽을 것 (이 순서)

1. 이 파일, [CONTRIBUTING.md](CONTRIBUTING.md) 3.1(설계 원칙)·5.1(TDD)·5.2(테스트 티어)·5.3(커버리지 100%)·6(커밋).
2. 태스크가 속한 `specs/<NNN>-*/tasks.md` — 맨 위 "공통"과 **내 태스크 절** 전체(AC·테스트·수정 파일·커밋·메모).
3. 같은 폴더의 `spec.md`(내 태스크의 AC만)와 `contract.md` — 값·문구·필드·상태 코드·클래스는 계약을 **그대로 복사**한다.
4. 수정 파일과 그 기존 테스트, 주변 코드. 프론트엔드면 [frontend/AGENTS.md](frontend/AGENTS.md)(Next.js 문서 확인 규칙)도.

### 2. TDD 절차 (`.claude/skills/spec-implement/SKILL.md` "태스크마다"와 같다)

1. **테스트 작성** — tasks.md의 위치·이름 그대로. 백엔드 테스트 파일 맨 위에 티어 마커(`pytestmark = pytest.mark.unit` 등).
2. **RED** — 그 테스트만 돌려 **실패를 눈으로 확인**한다. 실패 이유가 "동작이 아직 없어서"여야 한다.
   백엔드 `uv run pytest <파일>::<함수> -v --no-cov`, 프론트 `pnpm --dir frontend exec vitest run <파일> -t "<이름>"`.
   `유형: 확인 테스트`가 처음부터 통과하면 보고서에 `RED N/A`. 확인 테스트가 아닌데 처음부터 통과하면 멈추고 보고한다.
3. **GREEN** — 테스트를 통과시키는 최소 구현.
4. **리팩터링** — 필요할 때만, 그린 유지.
5. **VERIFY** — tasks.md "공통"의 VERIFY 명령. 없으면:
   백엔드를 건드렸으면 `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`,
   프론트를 건드렸으면 `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`.
   e2e 태스크면 그 e2e 파일도. 커버리지 100% 미만이면 **이 태스크 범위 안에서만** 테스트를 보탠다.
6. **COMMIT** — 아래 형식으로 커밋 **하나**.

설계 원칙: `Any`·맨 컬렉션·`# type: ignore` 금지(TS `any`·`@ts-ignore` 금지), 도메인은 `setlister.api`에 의존하지 않음, ML 모델은 Protocol 뒤,
구현이 하나뿐인 추상화는 만들지 않는다. 새 의존성(패키지)은 태스크가 적어 둔 것만 넣는다. 아니면 멈추고 보고한다.

### 3. 커밋

```
<tasks.md의 "커밋:" 줄 그대로>

Task: <NNN>-T<n>
Co-Authored-By: Codex <noreply@openai.com>
```

- 로컬 커밋만. **push·PR·원격 이슈 금지.** 파일 이름으로 스테이징(`git add -A`·`git add .` 금지). 커밋 전 `git status`로 범위 밖 파일이 없는지 본다.
- `--no-verify`·`--amend`·`git reset`으로 커밋 이동·rebase·`git stash` 금지. 훅이 실패하면 고쳐서 **새** 커밋.
- 검토 피드백(`--fix`)으로 고칠 때도 같은 태스크 안에서 **새 커밋**, 같은 `Task:` 트레일러. 제목은 `fix(<scope>): <무엇을>`.
- 커밋 직후 `git log -1 --format=%B`로 두 트레일러를 확인한다.
- 이 체크아웃은 git worktree일 수 있다. `.git`이 파일(링크)이면 메인 저장소 `/Users/buschanny/toy/setlister`의 작업 트리는 건드리지 않는다.

### 4. 환경

- 백엔드: `uv sync` 후 `uv run …`. 새 venv를 따로 만들거나 `uv cache prune/clean`을 돌리지 않는다. 무거운 설치 전 `df -h /`로 여유 500MB 이상 확인.
- 프론트엔드는 Node 22. `node --version`이 22가 아니면 pnpm·node·npx와 node 훅이 도는 `git commit` 앞에 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`.
  설치는 `pnpm --dir frontend install --frozen-lockfile`. 새 체크아웃에서 typecheck가 `LayoutProps` 오류를 내면 `pnpm --dir frontend exec next typegen`을 한 번 돌린다.
- 명령은 포그라운드. 10분을 넘길 명령은 쪼갠다.
- e2e 전: 8000·3000 포트가 비어 있어야 한다(`lsof -i :8000 -i :3000`). 내가 띄우지 않은 서버는 끄지 않고, 내가 띄운 서버는 끝나면 끈다.
  백엔드 e2e 전 `sqlite3 data/setlister.db "select id,status from sources;"`에 끝나지 않은 행이 있으면 멈추고 보고한다.
- zsh에서 셸 변수 이름 `status`는 읽기 전용이다. 종료 코드는 `rc`에 담는다.
- 테스트는 실제 `data/`를 건드리지 않는다(`isolated_data_root`, 임시 DB, e2e는 `data/e2e.db`·`data/e2e-sources`). 비밀을 파일에 쓰지 않고 `.env`를 읽거나 출력하지 않는다.

### 5. 멈추는 조건 (고치지 말고 보고서에 적고 끝낸다)

- 태스크 절이 없거나 `담당: Codex`가 아니다. 또는 spec.md "미결 사항"이 `없음`이 아니다.
- 계약·태스크와 실제 코드가 맞지 않는다(함수 이름이 다름, 기존 테스트와 충돌, 계약대로면 다른 테스트가 깨짐).
- 목록 밖 파일, 문서, 새 의존성이 필요하다. 제품 결정(사용자만 정할 것)이 필요하다.
- GREEN을 세 번 시도해도 안 된다. VERIFY가 이 태스크와 무관한 이유로 실패한다.
- 디스크 500MB 미만, 포트 점유 해소 안 됨, DB에 끝나지 않은 작업 행.

멈출 때 만든 미완성 변경은 커밋하지 않고 `git checkout -- <파일>`로 되돌린다(새 파일은 지운다). 작업 트리를 깨끗하게 남긴다.

### 6. 보고

`.agent-reports/<NNN>-T<n>.md`(gitignore됨)에 한국어로:

1. `<NNN>-T<n> <태스크 제목> — DONE | STOPPED`
2. RED: 실행한 명령과 실패 요약(또는 `N/A — 확인 테스트`) / GREEN: 통과 명령
3. VERIFY 명령과 결과 원문 요약(`N passed`, 커버리지 줄)
4. 커밋 해시와 `git show --stat HEAD` 파일 목록
5. 내가 내린 작은 결정(계약이 정하지 않은 구현 세부), 범위 밖 발견, 확인 못 한 것
6. STOPPED면: 무엇이 막았는지, Claude가 문서·태스크에서 무엇을 정하면 되는지
7. `git status --short` 결과(깨끗해야 한다)

보고서를 쓴 뒤 터미널 마지막 줄에 `DONE <NNN>-T<n>` 또는 `STOPPED <NNN>-T<n>: <한 줄 이유>`를 출력하고 다음 지시를 기다린다.
