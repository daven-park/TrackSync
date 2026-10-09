# 009 계약

## 사용하는 API
| 호출 | 성공 | 실패 처리 |
|---|---|---|
| `POST /jobs/youtube` JSON `{"url"}` | 202 `{jobId, status}` | 아래 에러 표 |
| `POST /jobs/video` multipart `file` | 202 `{jobId, status}` | 아래 에러 표 |

모두 `credentials: "include"`.

## 화면 — `/` (`frontend/src/app/page.tsx`, server component — 데이터 fetch 없음)
- 소개: 제목 "노래방송 다시보기의 셋리스트를 타임스탬프로", 설명 "링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아
  유튜브 댓글용 타임스탬프 목록을 만들어요."
- 그 아래 `SubmitPanel`, 그 아래 `JobList`(010).
- 기존 `getSongs`/`SongsTable`/카탈로그 e2e(`frontend/e2e/catalog.spec.ts`)는 지운다.

## 컴포넌트 — `SubmitPanel` (`frontend/src/components/submit-panel.tsx`, client)
- props 없음. 내부 상태: `mode: "youtube" | "file"`, `url`, `file`, `submitting`, `error`.
- 탭: `role="tablist"`, 탭 2개(`role="tab"`, `aria-selected`) "YouTube 링크" / "파일 업로드", 패널 `role="tabpanel"`.

링크 패널
- `<input type="url" aria-label="YouTube 링크" placeholder="https://www.youtube.com/watch?v=…">`
- 버튼 "분석 시작": `url.trim()`이 비었거나 제출 중이면 `disabled`.

파일 패널
- 드롭 영역(`aria-label="파일을 여기에 끌어다 놓으세요"`): dragover 시 강조, drop 시 파일 1개면 선택.
- 숨은 `<input type="file" accept="video/*,audio/*">` + 버튼 "파일 선택".
- 선택되면 `파일명 · 12.3MB` 표시. 안내 "최대 500MB · 영상 또는 오디오 파일".
- 버튼 "분석 시작": 파일 없거나 제출 중이면 `disabled`.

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
| 422 (링크) | 영상 정보를 읽을 수 없어요. 링크를 확인해 주세요 |
| 그 밖의 상태 | 요청을 처리하지 못했어요 (상태 코드 N) |
| fetch 예외 | 서버에 연결할 수 없어요 |

- 에러는 `role="alert"`로 표시. 다시 입력하면 지운다.
- 성공(202): `router.push(\`/jobs/${jobId}\`)`.
- 제출 중: 버튼 문구 "제출 중…", 비활성. 끝나면(실패 시) 다시 활성.
