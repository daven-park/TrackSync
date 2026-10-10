# 009 계약

## 사용하는 API
| 호출 | 성공 | 실패 처리 |
|---|---|---|
| `POST ${API_URL}/jobs/youtube` JSON `{"url"}` (`Content-Type: application/json`) | 202 `{jobId, status}` | 아래 에러 표 |
| `POST ${API_URL}/jobs/video` multipart `file` | 202 `{jobId, status}` | 아래 에러 표 |

- 모두 `credentials: "include"`. `API_URL`은 `frontend/src/lib/auth.ts`(008)의 것을 쓴다.
- 202 본문은 `SubmitPanel` 안의 타입 가드(`isJobCreated`: `jobId`가 number인 객체)로 좁힌다 — `as` 단언 없음 (CONTRIBUTING.md 3.1).
  가드를 통과하지 못하면 "그 밖의 상태"로 본다.

## 화면 — `/` (`frontend/src/app/page.tsx`, server component — 데이터 fetch 없음, `async` 아님)
- `<main>` 안에 소개 + `SubmitPanel`. 소개 제목이 이 화면의 `<h1>`이다 (셸 e2e가 본문 시작점으로 쓴다).
- 소개: 제목 "노래방송 다시보기의 셋리스트를 타임스탬프로", 설명 "링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아
  유튜브 댓글용 타임스탬프 목록을 만들어요."
- 010이 이 아래에 `JobList`를 붙인다 (009에는 없다).
- 지우는 것: `getSongs`·`SongsTable`·async `Home`·`v8 ignore` 블록, 카탈로그 e2e(`frontend/e2e/catalog.spec.ts`), `page.test.tsx`의
  카탈로그 테스트. 백엔드 `/songs` API는 그대로 둔다. 홈은 동기 컴포넌트라 `page.test.tsx`에서 RTL로 직접 테스트한다
  (`SubmitPanel`이 쓰는 `next/navigation`은 mock).
- 한국어 문구에는 `break-keep`(`word-break: keep-all`)을 쓴다 — 단어 중간에서 줄바꿈하지 않는다.

## 컴포넌트 — `SubmitPanel` (`frontend/src/components/submit-panel.tsx`, client)
- props 없음. 내부 상태: `mode: "youtube" | "file"`, `url`, `file: File | null`, `submitting`, `error`.
- 탭: `role="tablist"`, 탭 2개(`role="tab"`, `aria-selected`) "YouTube 링크" / "파일 업로드", 패널 `role="tabpanel"`. 기본 "YouTube 링크".
- 색은 토큰 클래스만 (`bg-surface-container-low`, `text-on-surface`, `bg-primary` 등), 와이어프레임의 AI 모델 설정·"붙여넣기"·
  "최근 라이브 가져오기"·가창 감지기 토글·4K/60FPS 문구는 없다 (wireframe-analysis W-24~W-31).

링크 패널
- `<input type="url" aria-label="YouTube 링크" placeholder="https://www.youtube.com/watch?v=…">`
- 버튼 "분석 시작": `url.trim()`이 비었거나 제출 중이면 `disabled`.

파일 패널
- 드롭 영역(`aria-label="파일을 여기에 끌어다 놓으세요"`): `dragover`에서 기본 동작을 막아 놓기를 허용하고, `drop`이면 파일 1개일 때 선택.
  (드래그 강조 스타일은 없다.)
- "파일 선택": `<label>` 버튼 안의 `<input type="file" accept="video/*,audio/*" className="sr-only">` — 라벨 클릭·키보드로 파일 대화상자가 열린다
  (`getByLabelText("파일 선택")`이 input). 파일 없이 닫으면(변경 이벤트에 파일이 없으면) 아무것도 바꾸지 않는다.
- 선택되면 `파일명 · 12.3MB` 표시 (`크기 / (1024 × 1024)`의 소수 첫째 자리). 안내 "최대 500MB · 영상 또는 오디오 파일".
- 버튼 "분석 시작": 파일 없거나 제출 중이면 `disabled`.
- 드롭·선택 어느 쪽이든 같은 검증을 거친다. 거절되면 이전 선택도 지워진다 (선택된 파일 없음 + 에러).

클라이언트 검증 (요청 전)
| 조건 | 문구 |
|---|---|
| 드롭한 파일 2개 이상 | 파일은 한 번에 하나만 올릴 수 있어요 |
| `file.size > 500 * 1024 * 1024` | 500MB 이하 파일만 올릴 수 있어요 |

에러 (응답 후)
| 응답 | 문구 |
|---|---|
| 401 | 로그인이 필요해요 + 링크 "로그인하기" → `/login` |
| 413 | 500MB를 넘는 영상은 아직 처리할 수 없어요 |
| 422 (링크 탭) | 영상 정보를 읽을 수 없어요. 링크를 확인해 주세요 |
| 그 밖의 상태 (파일 탭의 422 포함), 본문이 가드를 통과하지 못한 202 | 요청을 처리하지 못했어요 (상태 코드 N) |
| fetch 예외 | 서버에 연결할 수 없어요 |

- 에러는 `role="alert"`로 표시. 다시 입력하거나 파일을 고르거나 탭을 바꾸면 지운다.
- 성공(202): `router.push(\`/jobs/${jobId}\`)` (`next/navigation`).
- 제출 중: 버튼 문구 "제출 중…", 비활성. 끝나면(실패 시) 다시 활성.

## 수집 데이터 루트 (R9, AC-15)
```python
# ingest/pipeline.py
def data_root() -> Path   # Path(os.environ.get("SETLISTER_DATA_ROOT", "data/sources"))
DATA_ROOT: Path = data_root()   # import 시점에 한 번. 기존 테스트의 monkeypatch(`pipeline.DATA_ROOT`)는 그대로 통한다
```
- `jobs.py`(업로드 라우트)와 파이프라인은 지금처럼 호출 시점의 `pipeline.DATA_ROOT`를 쓴다 — 바뀌는 것은 초깃값뿐이다.
- 경로는 서버 프로세스의 작업 디렉터리 기준 (e2e 백엔드는 레포 루트에서 뜬다).
- `frontend/e2e/e2e-env.ts`의 `E2E_ENV`에 `SETLISTER_DATA_ROOT: "data/e2e-sources"`를 더한다 — 백엔드 webServer가 이 값을 받는다 (006~007과 같은 자리).
  `data/e2e-sources/`는 루트 `.gitignore`에 넣는다. 정상 경로에서는 작업이 끝나면 `data/e2e-sources/<id>`가 지워진다(004).
- e2e AC-14(`frontend/e2e/submit.spec.ts`): 3초 무음 wav를 테스트 안에서 버퍼로 만들어 `setInputFiles` — 바이너리 픽스처를 커밋하지 않고,
  네트워크(YouTube)를 쓰지 않는다. 확인은 `/jobs/<숫자>`로 주소가 바뀌는지까지다.
