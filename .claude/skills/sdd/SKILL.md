---
name: sdd
description: Spec-driven development flow for setlister. Takes a spec number or a feature request and runs spec-define → spec-tasks → spec-implement → spec-verify in order, gating each stage, until the feature is verified. Use whenever the user asks to build, implement, continue, or "진행" a feature or spec in this project (e.g. "002 진행해줘", "업로드 화면 만들어줘", "다음 스펙 진행해줘", "새 기능 추가해줘").
---

# SDD 흐름 (오케스트레이터)

기능 하나를 **스펙 정의 → 태스크 정의 → 기능 구현 → 테스트·검증**까지 끊지 않고 끝낸다. 각 단계는 별도
스킬이고, 이 스킬은 순서와 단계 사이의 관문만 책임진다. 단계를 건너뛰거나 순서를 바꾸지 않는다.

## 0. 대상 스펙 정하기

1. `specs/README.md`를 읽는다.
2. 요청 해석
   - 번호(`002`, `SPEC-002`) → `specs/002-*/`.
   - "다음 스펙" → 현황 표에서 status가 Done이 아니고 `depends_on`이 모두 Done인 첫 스펙.
   - 기능 설명 → 현황 표·ML 보류 표·[wireframe-analysis.md](../../../docs/wireframe-analysis.md)에서 맞는 스펙을 찾는다.
     없으면 새 스펙이다 (1단계가 만든다).
3. **ML 보류**(README의 ML 보류 표, 017~021)에 해당하면 구현하지 않는다. 무엇이 막고 있는지(모델·데이터 결정)와
   그 결정에 필요한 정보를 보고하고 끝낸다.
4. `depends_on` 중 Done이 아닌 스펙이 있으면 멈추고 AskUserQuestion으로 묻는다 — 추천: "의존 스펙부터 진행".
   승인하면 의존 스펙에 대해 이 흐름 전체를 먼저 돌린 뒤 돌아온다.

## 1~4. 단계 실행

**3단계(구현)는 기본으로 [codex-relay](../codex-relay/SKILL.md)가 맡는다**: Claude는 설계·검토만 하고, `담당: Codex` 태스크를 Codex에게
하나씩 넘긴다(역할 경계는 AGENTS.md). spec-implement를 Claude가 직접 돌리는 것은 `담당: Claude` 태스크이거나 사용자가 Codex 없이 하라고 했을 때뿐이다.

현재 `status`(spec.md frontmatter)로 시작 단계를 정하고, 단계마다 **Skill 도구로 해당 스킬을 호출**한다.
이미 지난 단계도 관문 확인을 위해 "확인 모드"로 한 번 호출한다 (산출물을 검사만 하고, 고칠 게 없으면 바로 통과).

| status | 1 spec-define | 2 spec-tasks | 3 spec-implement | 4 spec-verify |
|---|---|---|---|---|
| (없음) / Draft | 실행 | 실행 | 실행 | 실행 |
| Ready | 확인 | 실행 | 실행 | 실행 |
| Planned | 확인 | 확인 | 실행 | 실행 |
| In Progress | 확인 | 확인 | 이어서 (체크 안 된 태스크부터) | 실행 |
| Done | — | — | — | — (완료 보고만) |

## 관문 (다음 단계로 넘어가기 전에 이 스킬이 직접 확인)

| 넘어가는 곳 | 확인할 것 |
|---|---|
| 1 → 2 | spec.md "미결 사항"이 `없음`. 모든 AC에 티어. contract.md 있음. status `Ready` 이상 |
| 2 → 3 | tasks.md의 "수용 기준 → 태스크" 표가 spec.md의 AC를 빠짐없이 덮음. 모든 태스크에 테스트·수정 파일·커밋 줄. status `Planned` 이상 |
| 3 → 4 | 모든 태스크 체크박스(RED·GREEN·VERIFY·COMMIT) 체크. `git status`에 이 스펙 관련 미커밋 변경 없음. status `In Progress` |
| 4 → 끝 | status `Done`, spec.md "검증 기록" 채워짐, specs/README.md 현황 갱신 |

관문을 통과하지 못하면 그 단계 스킬을 다시 호출해 고치게 한다. 같은 관문에서 두 번 막히면 멈추고 보고한다.

## 멈추는 조건 (사용자에게 넘긴다)

- 사용자가 정해야 하는 미결 사항 → AskUserQuestion (추천안을 첫 번째로). 답을 받으면 반영하고 계속한다.
- 의존 스펙 미완료, ML 보류.
- spec-verify가 실패를 두 번 고치고도 통과하지 못함.
- 스펙 범위를 넘는 변경이 필요해 보임 → 새 스펙을 제안하고 멈춤.
- push·PR·원격 이슈 같은 외부 작업 → 이 흐름은 **로컬 커밋까지만** 한다. 하려면 사용자에게 따로 묻는다.

## 보고 (흐름이 끝났을 때)

1. 스펙 번호·제목, 단계별 결과 한 줄씩
2. 이번 흐름의 커밋 목록 (`git log --oneline <시작 커밋>..HEAD`)
3. 최종 검증 수치 (`N passed`, 커버리지 — CONTRIBUTING.md 5.5 형식 원문)
4. specs/README.md 기준 다음 차례 스펙

## 실행 규칙 (메인 세션·서브 에이전트 공통)

이 흐름을 돌리는 쪽은 누구든 아래를 지킨다. 서브 에이전트에게 맡길 때는 이 절을 읽으라고만 하면 된다.

**커밋**
- 로컬 커밋만. push·PR·원격 이슈는 사용자가 따로 승인했을 때만.
- 파일 이름으로 스테이징 (`git add -A`·`git add .` 금지). 커밋마다 `git status`로 다른 변경이 섞이지 않았는지 본다.
- `--no-verify`·`--amend`·커밋 되돌리기(`git reset` 커밋 이동, rebase) 금지. 훅이 실패하면 고쳐서 **새** 커밋.
- 메시지는 태스크의 "커밋" 줄 그대로 + 시스템이 지정한 attribution 줄. 커밋 직후 `git log -1 --format=%B`로 확인하고,
  빠졌으면 고치지 말고 보고한다. 테스트만 추가하는 커밋은 `test(...)`.

**환경**
- 프론트엔드 명령은 Node 22가 필요하다. `node --version`이 18이면 pnpm·node·npx 명령과 node 훅이 도는 `git commit` 앞에
  `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`를 붙인다.
- 명령은 포그라운드로 돌린다 (백그라운드 bash 작업이 멈춘 적이 있다).
- e2e 전: 8000·3000 포트가 비어 있어야 한다. 다른 세션이 쓰고 있으면 기다리고, 내가 띄우지 않은 서버는 끄지 않는다.
  내가 띄운 서버는 끝나면 끈다.
- 백엔드 e2e 전: `sqlite3 data/setlister.db "select id,status from sources;"`에 끝나지 않은 행이 있으면 멈추고 보고한다
  (시작 시 복구가 그 작업의 오디오를 지울 수 있다).

**데이터·비밀**
- 테스트는 실제 `data/`를 건드리지 않는다 (`isolated_data_root`, 임시 DB, e2e는 `data/e2e.db`·`data/e2e-sources`).
- 서버는 `SETLISTER_JWT_SECRET`(32바이트 이상) 없이 뜨지 않는다. e2e는 `frontend/e2e/e2e-env.ts`가 넣는다. 화면 확인용으로
  직접 띄울 땐 그 프로세스 환경에만 임시 값을 넣는다. 비밀을 파일에 쓰지 않고, `.env`를 읽거나 출력하지 않는다.
- 기존 테이블에 컬럼을 더하는 변경은 기존 로컬 DB에 반영되지 않는다 (`create_all`은 새 테이블만 만든다). 필요하면 멈추고 보고한다.
  사용자 DB를 손으로 고치지 않는다.

**화면 확인 (UI 스펙)**
- 스크린샷은 Playwright나 앱 내 브라우저로 찍어 `<scratchpad>/<NNN>/`에 저장하고 커밋하지 않는다. 시드 DB·mock 중 무엇을 썼는지 적는다.
- 라이트·다크·375px, 콘솔 에러 여부. 확인 못 한 것은 "확인 못 함"과 이유.

**보고**: 위 "보고" 네 항목 + 태스크별 `T<n> — RED / GREEN / 해시`, AC → 테스트 → 결과 표, 범위 밖 발견, `git status` 깨끗함 확인.
