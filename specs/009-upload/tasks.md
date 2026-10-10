# 009 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).

공통
- 컴포넌트 테스트 파일: `frontend/src/components/submit-panel.test.tsx` — `fetch`는 `vi.stubGlobal("fetch", …)`, `next/navigation`은
  `vi.hoisted` + `vi.mock`(`useRouter: () => ({ push })`). 파일은 `new File([...], name)`로 만들고 `fireEvent.change`/`fireEvent.drop`으로 넣는다
  (`@testing-library/user-event`는 없다). 새 분기는 그 분기를 만드는 태스크의 같은 커밋 안에서 테스트한다 (커밋마다 커버리지 100%).
- VERIFY
  - 프론트엔드: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (라인·브랜치·함수·구문 100%).
  - 백엔드(T1): `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (라인·브랜치 100%).
  - e2e 태스크(T2, T4, T16): 해당 spec 파일도 실행 (`pnpm --dir frontend exec playwright test e2e/<파일>`; 8000·3000 포트가 비어 있어야 한다 —
    Playwright가 서버를 재사용하지 않는다). 백엔드 e2e 전에 `sqlite3 data/setlister.db "select id,status from sources;"`로 진행 중인 작업이 없는지 본다.
  - 모든 프론트엔드 명령은 Node 22 PATH에서 실행한다.
- 새 파일: `frontend/src/components/submit-panel.tsx`(T3), `tests/test_data_root.py`(T1), `frontend/e2e/data-root.spec.ts`(T2), `frontend/e2e/submit.spec.ts`(T16).

기존 테스트 변경 (계약 변경: 임시 카탈로그 홈이 업로드 홈으로 바뀐다 — 백엔드 `/songs`와 그 테스트는 그대로)
- T4: `frontend/src/app/page.test.tsx`의 `getSongs`·`SongsTable` 테스트 4개를 지우고 새 홈 테스트로 교체한다 (홈에서 카탈로그가 사라지는 동작).
  `frontend/e2e/catalog.spec.ts`를 삭제한다 ("Song Catalog" 제목이 더는 없다).
- `frontend/e2e/shell.spec.ts`는 바꾸지 않는다 — 본문 시작점으로 쓰는 `getByRole("heading", { level: 1 })`을 T4의 새 `<h1>`이 이어받는다.
  `frontend/e2e/login.spec.ts`("로그인 상태면 `/`로 간다")도 그대로 통과해야 한다.
- 기존 백엔드 `isolated_data_root` 픽스처(`pipeline.DATA_ROOT` monkeypatch)는 T1 이후에도 그대로 통한다 (`DATA_ROOT`는 여전히 모듈 속성).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T4 |
| AC-2 | T3 |
| AC-3, AC-4 | T5 |
| AC-5 | T12 |
| AC-6 | T13 |
| AC-7 | T14 |
| AC-8 | T15 |
| AC-9 | T7 |
| AC-10, AC-11 | T9 |
| AC-12 | T10 |
| AC-13 | T11 |
| AC-14 | T16 (선행: T1, T2) |
| AC-15 | T1, T2 |
| AC-16 | T8 |
| AC-17 | T6 |

## 태스크

### T1 수집 데이터 루트를 환경 변수 `SETLISTER_DATA_ROOT`로 정한다 (기본 `data/sources`)
- AC: AC-15
- 테스트: unit — tests/test_data_root.py ("defaults the data root to data/sources", "reads the data root from SETLISTER_DATA_ROOT")
- 수정 파일: src/setlister/ingest/pipeline.py (`data_root()` + `DATA_ROOT = data_root()`)
- 커밋: feat(ingest): read the data root from SETLISTER_DATA_ROOT
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 e2e 백엔드가 자기 전용 데이터 디렉터리(`data/e2e-sources`, gitignore)를 쓴다
- AC: AC-15
- 테스트: e2e — frontend/e2e/data-root.spec.ts ("points the pipeline at the e2e data root", "git-ignores the e2e data root" — `E2E_ENV`를 넣어 `uv run python -c`로 `DATA_ROOT`를 출력하고, `git check-ignore`로 그 아래 경로를 확인)
- 수정 파일: frontend/e2e/e2e-env.ts, .gitignore
- 커밋: chore(e2e): give the e2e backend its own data directory
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 탭으로 링크 입력과 파일 업로드를 전환한다
- AC: AC-2
- 테스트: unit — submit-panel.test.tsx ("switches between link and file inputs")
- 수정 파일: frontend/src/components/submit-panel.tsx (새 파일 — 탭 + 링크 입력 + 드롭 영역 자리)
- 커밋: feat(ui): switch between YouTube link and file upload inputs
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 홈의 카탈로그 화면을 소개 문구 + 제출 패널로 바꾼다
- AC: AC-1
- 테스트: unit — frontend/src/app/page.test.tsx (카탈로그 테스트 제거, "shows the intro and the submit panel without a song table")
- 수정 파일: frontend/src/app/page.tsx, frontend/e2e/catalog.spec.ts(삭제)
- 커밋: refactor(ui): replace the catalog home page with the upload page
- 검증: e2e shell.spec.ts·login.spec.ts가 새 홈에서 통과한다 (`<h1>` 유지)
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 링크를 넣고 분석 시작을 누르면 YouTube 작업을 제출한다 (빈 링크면 비활성)
- AC: AC-3, AC-4
- 테스트: unit — submit-panel.test.tsx ("submits a YouTube link", "disables submit for an empty link")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): submit YouTube links for analysis
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 제출 중에는 버튼이 "제출 중…"이 되고 비활성이다
- AC: AC-17
- 테스트: unit — submit-panel.test.tsx ("shows a busy button while the request is pending")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): disable the submit button while a request is pending
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 제출이 성공하면 결과 화면으로 이동한다
- AC: AC-9
- 테스트: unit — submit-panel.test.tsx ("navigates to the job page after submitting", "does not navigate when the 202 body has the wrong shape")
  — 두 번째 테스트는 타입 가드의 `else`를 덮는다 (Vitest v8 브랜치 커버리지가 `if`의 암묵적 else도 세므로 같은 커밋에서 필요). 그 경우의 오류 문구는 T8.
- 수정 파일: frontend/src/components/submit-panel.tsx (`isJobCreated` 타입 가드)
- 커밋: feat(ui): open the result page after a successful submission
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 성공이 아닌 응답이나 모양이 다른 202는 일반 오류 문구로 알린다 (T7에서 이동하지 않기만 하던 경우에 문구를 붙인다)
- AC: AC-16
- 테스트: unit — submit-panel.test.tsx ("reports other statuses", "reports a 202 whose body has the wrong shape")
- 수정 파일: frontend/src/components/submit-panel.tsx (`role="alert"` 오류 표시)
- 커밋: feat(ui): report unexpected submission responses
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 용량 초과(413)와 읽을 수 없는 링크(422)를 알려준다
- AC: AC-10, AC-11
- 테스트: unit — submit-panel.test.tsx ("explains 413 and 422 responses")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): explain oversized and unreadable submissions
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 401이면 로그인 안내를 보여준다
- AC: AC-12
- 테스트: unit — submit-panel.test.tsx ("prompts sign-in on 401")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): prompt sign-in when a submission is unauthorized
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 네트워크 오류를 알리고 버튼을 다시 활성화한다
- AC: AC-13
- 테스트: unit — submit-panel.test.tsx ("recovers from a network error")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): recover from network errors on submit
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 "파일 선택"으로 고른 파일을 multipart로 제출한다 (파일이 없으면 비활성)
- AC: AC-5
- 테스트: unit — submit-panel.test.tsx ("uploads the chosen file", "disables submit without a file" — 파일 없이 닫은 대화상자·Enter 제출 포함, 계약의 "탭을 바꾸면 에러를 지운다"는 "clears the error when the tab changes")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): upload a chosen file for analysis
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 드롭 영역에 놓은 파일을 선택하고 이름·크기를 보여준다
- AC: AC-6
- 테스트: unit — submit-panel.test.tsx ("selects a dropped file and shows its name and size", "ignores a drop without files" (파일 없이 닫은 선택 대화상자는 T12가 이미 덮는다))
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): accept files by drag and drop
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T14 파일 여러 개를 놓으면 거절한다
- AC: AC-7
- 테스트: unit — submit-panel.test.tsx ("rejects dropping multiple files")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): reject multiple dropped files
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T15 500MB 초과 파일은 요청 없이 거절한다
- AC: AC-8
- 테스트: unit — submit-panel.test.tsx ("rejects files over 500MB without uploading")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): reject oversized files before uploading
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T16 로그인 사용자가 wav를 올리면 결과 화면으로 간다 (e2e)
- AC: AC-14
- 유형: 확인 테스트 — T1·T2 이후, T12·T7 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/submit.spec.ts (3초 무음 wav를 테스트 안에서 버퍼로 생성해 `setInputFiles` — 바이너리 픽스처를 커밋하지 않는다, 네트워크 없음)
- 수정 파일: frontend/e2e/submit.spec.ts
- 커밋: test(e2e): cover uploading a file and opening its result page
- [x] RED N/A (T12·T7에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
