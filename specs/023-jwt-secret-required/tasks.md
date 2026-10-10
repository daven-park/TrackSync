# 023 태스크

공통: `tests/conftest.py`의 autouse 픽스처가 모든 테스트에 테스트 전용 비밀키를 넣는다 (T1부터). 비밀키 없음·짧음을
검증하는 테스트는 같은 `monkeypatch`로 `delenv`/`setenv`한다. 실제 프로세스를 띄우는 e2e(`tests/test_e2e_server.py`)는
`os.environ`을 상속하므로 그 비밀키로 뜬다. 거부 e2e는 변수를 뺀 env를 넘긴다 — 시작 전에 실패하므로 `data/`를 건드리지 않는다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T4 |

## 태스크

### T1 `SETLISTER_JWT_SECRET`이 없으면 `jwt_secret()`이 실패한다
- AC: AC-1
- 테스트: unit — tests/test_jwt_secret.py::test_jwt_secret_requires_the_env_var
- 수정 파일: src/setlister/api/auth.py, tests/conftest.py (기본값을 없애면 기존 토큰 테스트가 테스트 비밀키를 받아야 그린을 유지한다)
- 커밋: feat(api): read the JWT secret only from SETLISTER_JWT_SECRET
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 32바이트 미만 비밀키를 거부하고 32바이트는 받는다
- AC: AC-2, AC-3
- 테스트: unit — tests/test_jwt_secret.py::test_jwt_secret_rejects_a_31_byte_secret, ::test_jwt_secret_accepts_exactly_32_bytes (경계 가드 — T1 이후 통과)
- 수정 파일: src/setlister/api/auth.py
- 커밋: feat(api): reject JWT secrets shorter than 32 bytes
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 서버가 비밀키 검사를 통과하지 못하면 DB를 건드리기 전에 시작을 거부한다
- AC: AC-4
- 테스트: integration — tests/test_auth.py::test_app_refuses_to_start_without_a_jwt_secret (`create_all`·`recover_on_startup`을 patch해 안 불림 확인)
- 수정 파일: src/setlister/api/main.py, README.md, CONTRIBUTING.md, .env.example (`.env` 없이 서버가 뜬다는 실행 안내가 이 태스크부터 틀리므로 함께 고친다)
- 커밋: feat(api): refuse to start without a valid JWT secret
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 실제 uvicorn 프로세스가 비밀키 없이 시작을 거부한다
- AC: AC-5, AC-6
- 유형: 확인 테스트 — T3 이후 통과
- 테스트: e2e — tests/test_e2e_server.py::test_server_refuses_to_start_without_a_jwt_secret. AC-6은 기존 frontend/e2e/auth.spec.ts ("starts signed in as the e2e user")를 다시 돌려 확인
- 수정 파일: —  (테스트만)
- 커밋: test(e2e): confirm a real server refuses to boot without a JWT secret
- [x] RED N/A (T3에서 구현; 검사를 빼면 서버가 떠서 실패하는 것을 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
