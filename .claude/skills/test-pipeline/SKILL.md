---
name: test-pipeline
description: Run setlister's fixed, required test sequence for both backend (lint, format, type-check, unit, integration, 100% coverage gate, e2e) and frontend (lint, typecheck, 100% coverage gate, build, Playwright e2e) in a strict order and report raw pass counts plus per-file line/branch coverage numbers. Use whenever asked to run tests, verify coverage, or check the build for this project -- regardless of which session runs it, the same steps happen every time.
---

# Setlister 테스트 파이프라인

세션이 달라져도 항상 같은 순서로 검증하기 위한 고정 절차. 순서를 건너뛰거나
섞지 않는다. 각 단계는 이전 단계가 통과해야 다음으로 넘어간다 — 실패하면 그
자리에서 멈추고 원인을 고친 뒤 **같은 단계부터** 다시 시작한다 (뒷 단계로
건너뛰지 않는다).

## 실행 순서 (고정) — 백엔드

```bash
uv run ruff check .                        # 1. 린트
uv run ruff format --check .               # 2. 포맷
uv run mypy                                # 3. 타입 체크
uv run pytest -m unit --no-cov -v          # 4. 유닛 테스트
uv run pytest -m integration --no-cov -v   # 5. 통합 테스트
uv run pytest -q                           # 6. 유닛+통합 전체, 100% 라인+브랜치 커버리지 게이트
uv run pytest -m e2e --no-cov -v           # 7. e2e (실제 서버 필요, 느림 -- 항상 마지막)
```

## 실행 순서 (고정) — 프론트엔드 (`frontend/`)

```bash
pnpm lint         # 1. ESLint
pnpm typecheck    # 2. tsc --noEmit
pnpm test         # 3. Vitest, 100% 라인/브랜치/함수/구문 커버리지 게이트
pnpm build        # 4. next build (프로덕션 빌드까지 되는지)
pnpm test:e2e     # 5. Playwright -- 백엔드+프론트엔드를 실제로 띄워서 검증
                  #    (async 서버 컴포넌트처럼 Vitest가 못 다루는 부분은 여기서)
```

백엔드와 프론트엔드는 독립적으로 검증한다 — 어느 쪽을 고쳤는지에 따라 해당
스택만 돌리면 되고, 둘 다 고쳤다면 둘 다 돌린다.

## 새 테스트를 작성할 때 반드시 이 순서로 진행한다 (TDD, 기능 구현보다 먼저)

1. **테스트 파일을 만들기 전에** CONTRIBUTING.md 5.2 표로 티어
   (`unit`/`integration`/`e2e`)를 먼저 정한다. 표와 실제로 하려는 것이 안
   맞으면 코드를 쓰기 전에 표부터 고친다.
2. 정한 티어를 파일 최상단에 `pytestmark = pytest.mark.<티어>`로 적고,
   대상 코드가 아직 없거나 의도대로 동작하지 않는 상태에서 그걸 검증하는
   테스트를 작성한다 (RED).
3. 그 테스트를 통과시키는 최소한의 구현을 한다 (GREEN).
4. 클래스/모듈 하나를 마칠 때마다 전체 스위트가 아니라 **해당 파일부터** 실행해
   통과를 확인한다: `uv run pytest tests/test_<모듈>.py -v`.
5. 이 실행이 곧 티어 표기 검사다 -- `tests/conftest.py`의 수집 훅이 1번에서
   정한 마커가 실제로 있는지, `TestClient`를 쓰면서 `unit`으로만 마킹하지
   않았는지 이 시점에 검사한다. 위반이면 여기서 실행 자체가 막히므로
   6번으로 못 넘어간다 (이 훅 자체의 검증은
   `tests/test_test_tier_enforcement.py`).
6. 통과했을 때만 다음 클래스/모듈로 넘어간다.
7. 이 프로젝트는 Python(uv/pytest) + TypeScript(pnpm/Vitest) 조합이며 Gradle이
   없다 -- "빌드 성공 확인 후 다음으로" 규칙은 백엔드에서 `uv run pytest`,
   프론트엔드에서 `pnpm test`가 그 역할을 한다. `./gradlew test`는 이
   프로젝트에 없다.

## 보고 형식 (필수)

테스트를 실행한 뒤 "테스트 통과했습니다", "커버리지 100% 달성"처럼 요약
문장만 남기지 않는다. 항상 다음을 그대로 포함해서 보고한다.

- pytest가 출력한 실제 통과/실패 개수 (`N passed`, 있다면 `M failed`)
- `--cov-report=term-missing`이 출력한 파일별 표 전체
  (`Stmts / Miss / Branch / BrPart / Cover / Missing` 열) -- 요약하지 않고
  그대로 포함한다. 이 프로젝트는 파일당 클래스/함수가 적어 파일별 수치가 곧
  클래스별 수치다.

요약 문장은 표 뒤에 덧붙이는 건 괜찮지만 표를 대체할 수는 없다.

## 커버리지 미달 시

- 원인이 "테스트가 없어서"라면 새 테스트를 추가한다 (숫자 채우기용 트리비얼
  테스트는 금지 -- CONTRIBUTING.md 5.3).
- 원인이 "외부 의존성(네트워크/서브프로세스)이라 못 돌린다"라면 그 경계를
  mock으로 대체한다. 예: `unittest.mock.patch.object(oauth.google,
  "authorize_access_token", new=AsyncMock(return_value=...))` -- 실제 서비스는
  두드리지 않고, "그 결과를 받아 우리 코드가 무엇을 하는가"만 검증한다
  (`tests/test_auth.py` 참고, 근거는 CONTRIBUTING.md 5.4).
- `if __name__ == "__main__":` 가드나 추상 메서드 스텁처럼 정말 테스트
  불가능한 코드만 `# pragma: no cover`로 제외한다. 그 외 예외는 만들지 않는다.
- **프론트엔드**: `async` 서버 컴포넌트는 Vitest/RTL이 공식적으로 미지원 —
  로직을 동기 함수/컴포넌트로 뽑아 테스트하고 얇은 async 래퍼만
  `/* v8 ignore start */` ... `/* v8 ignore stop */`로 제외한다. `next/font/google`
  같은 빌드 타임 로더는 `vi.mock(...)`으로 목 처리한다. 근거는
  CONTRIBUTING.md 5.6.

## 참고

전체 정책과 그 근거(왜 100%인지, 왜 이 순서인지)는
[CONTRIBUTING.md](../../../CONTRIBUTING.md) 5장에 있다. 이 스킬은 "무엇을
어떤 순서로 하는가"만 규정하고, "왜"는 CONTRIBUTING.md가 담당한다.
