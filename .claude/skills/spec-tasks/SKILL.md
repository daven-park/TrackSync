---
name: spec-tasks
description: Stage 2 of setlister's SDD flow. Derives specs/<NNN>/tasks.md from a Ready spec — one tested behavior per task, every acceptance criterion mapped, each task with its test, files, and commit message, ordered so each can go RED then GREEN. Use after spec-define or to validate an existing task list; normally invoked by the sdd skill.
---

# 2단계 — 태스크 정의

산출물: `specs/<NNN>/tasks.md` (형식은 `specs/_template/tasks.md`). 끝나면 status `Planned`.

## 읽을 것

spec.md(AC), contract.md, 관련 코드와 기존 테스트 파일, CONTRIBUTING.md 5.1·5.2.

## 크기 규칙

태스크 하나 = **한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나** (CONTRIBUTING.md 5.1 0번).
제목 문장에 "그리고"가 들어가면 쪼갠다. AC 하나가 너무 크면 태스크 여러 개로 나눈다(같은 AC 표기).

## 절차

1. **순서**: 각 태스크가 앞 태스크까지만 있으면 RED → GREEN 할 수 있게 쌓는다.
   데이터 모델 → 순수 로직 → 도메인 서비스 → API → 화면 컴포넌트 → 화면 연결 → e2e.
2. **태스크마다**
   - 제목: 동작 한 문장 (`### T<n> …`)
   - `담당:` `Codex`(코드·테스트·설정) 또는 `Claude`(문서를 바꾸는 태스크). 구현은 Codex가 기본이다 —
     [codex-relay](../codex-relay/SKILL.md) "인계 가능한 태스크"의 규칙을 지킨다.
   - `AC:` 연결된 AC id
   - `테스트:` 티어 — 백엔드 `tests/<파일>.py::<함수>`, 프론트 `frontend/src/<파일>.test.tsx` + `it` 이름, e2e `frontend/e2e/<파일>.spec.ts` 또는 `tests/test_e2e_*.py`.
     **저장소 루트 기준 전체 경로**(commit-msg 훅 `scripts/agent_scope.py`가 이 줄과 `수정 파일:` 줄의 경로만 허용한다)
   - `수정 파일:` 소스 파일 전체 경로 (테스트 파일 제외, 1~2개 원칙 — 넘으면 이유를 적는다). 새 파일도 적는다. Codex 태스크에는 `*.md`·`docs/`·`specs/`를 넣지 않는다
   - `메모:` Codex가 다른 문서를 해석하지 않고 끝낼 수 있게: 따라 할 기존 코드, mock 경로, 바꾸면 안 되는 role·문구, 기대값의 contract.md 절, 새 의존성
   - `커밋:` Conventional Commits, scope 포함 (`feat(api): …`)
   - 체크박스 `- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT`
3. **확인 테스트**: 앞 태스크 때문에 처음부터 통과할 테스트(대개 e2e, 같은 코드 경로의 두 번째 진입점)는
   `- 유형: 확인 테스트 — <어느 태스크 이후 통과하는지>`를 붙인다.
4. **기존 테스트 변경**: 계약이 바뀌어 기존 테스트를 고치거나 지워야 하면, 어느 태스크에서 무엇을 왜 바꾸는지 적는다.
   찾는 법(077에서 Codex가 세 번 STOPPED한 원인):
   - 영역 안에 링크·버튼을 새로 넣으면 그 영역을 쓰는 e2e·단위 테스트에서 `.first()`·`getAllByRole(...)`·개수 기대를 `grep`한다.
     새 요소가 "첫 링크"·"링크 N개"를 바꾸면 그 파일을 그 태스크의 테스트 줄에 넣고 바꿀 셀렉터를 적는다.
   - `next/link`처럼 내부 타이머·옵저버를 만드는 컴포넌트를 넣으면 `vi.getTimerCount()` 기대가 있는 테스트를 찾아 처리법을 적는다(테스트에서 `<a>`로 흉내).
   - e2e 태스크가 앞선 태스크 뒤에 처음부터 통과할 것이면 반드시 `유형: 확인 테스트`와 가드 확인 방법을 적는다.
   - 계약에 기존 동작(오류 본문 등)을 적을 땐 출처 파일을 읽고 그대로 복사한다.
   - 아이콘(`svg`, Tailwind 기본 `display:block`)을 글자 앞에 붙이는 자리는 감싸는 요소의 배치(`inline-flex items-center`)와,
     flex 안에서 글자 조각이 칸으로 나뉘지 않게 글자를 `<span>` 하나로 감싸는 것까지 계약에 적는다.
   - (078) 계약의 각 줄·카드는 "가장 긴 값"(긴 제목, 배지가 다 붙은 줄)과 375px 세로 배치에서 어떻게 놓이는지 정한다:
     남는 폭을 차지할 쪽(`flex-1 min-w-0`), 줄어들면 안 되는 쪽(`shrink-0`), 세로 배치에서 늘어나면 안 되는 감싸개(`self-start`).
   - (079) 색으로 종류를 구분하는 범례는 토큰 이름이 아니라 `globals.css`의 라이트·다크 **실제 값**이 서로 다른지 확인해 고른다
     (다크에서 `secondary`와 `primary-container`는 같은 #b3b9f4).
   - (081) 설계 대조 점검 뒤 `fix` 태스크를 쓸 땐 **같은 스펙 앞 태스크가 방금 만든 테스트**도 바꿀 클래스·문구를 고정하고 있는지 `grep`하고, 있으면 그 변경을 메모에 적는다.
   - (081) 계약에 파이썬 코드 블록을 넣으면 커밋 전에 `uv run ruff format <contract.md>` — ruff가 마크다운 코드 블록도 검사한다.
5. **AC → 태스크 표**: spec.md의 모든 AC가 태스크 하나 이상에 연결. AC 없는 태스크는 만들지 않는다 — 리팩터링이
   필요하면 그것을 필요로 하는 AC의 태스크 안에 넣거나 `AC: — (선행 리팩터링: <이유>)`로 명시한다.
6. 맨 위에 그 스펙 공통 사항(주입할 mock, monkeypatch할 경로, VERIFY 명령 차이)을 짧게 적는다.
7. status `Planned`, specs/README.md 현황 갱신.
8. 커밋: `docs(spec): plan <NNN> tasks`.

## 확인 모드 (이미 Planned 이상)

- AC → 태스크 표가 모든 AC를 덮는지, 모든 태스크에 필드가 다 있는지만 확인한다.
- spec.md의 AC가 바뀌었는데 태스크가 따라가지 않았으면 고쳐서 커밋. 아니면 바꾸지 않고 "통과"만 보고.

## 완료 기준

- [ ] 모든 AC가 태스크에 연결되고, 고아 태스크가 없다
- [ ] 모든 태스크가 크기 규칙을 지키고 필드가 완비됐다
- [ ] 순서대로 따라 하면 각 태스크가 RED → GREEN 가능하다
- [ ] status Planned, README 갱신, 커밋됨
