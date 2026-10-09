# 008 계약

## 사용하는 API
| 호출 | 용도 |
|---|---|
| `GET /auth/me` (credentials include) | 200 → 홈으로, 401·네트워크 오류 → 로그인 카드 |
| `GET /auth/google/login` | 브라우저 이동 (fetch 아님) |

## 화면 — `/login` (`frontend/src/app/login/page.tsx`, client)

| 상태 | 보이는 것 |
|---|---|
| 확인 중 | 로그인 카드 자리에 "로그인 상태를 확인하고 있어요" |
| 비로그인 | 좌측 소개 패널 + 로그인 카드 |
| 로그인 | 아무것도 렌더하지 않고 `router.replace("/")` |

좌측 소개 패널 (768px 미만에선 카드 위로 쌓임)
- 로고 + "TrackSync"
- 제목: "노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요"
- 설명: "영상 링크나 파일을 올리면 노래 구간을 찾고, 유튜브 댓글에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요."

로그인 카드
- 제목: "TrackSync 시작하기"
- 링크(버튼 모양) "Google 계정으로 계속하기", `href = ${NEXT_PUBLIC_SETLISTER_API_URL}/auth/google/login`, Google 로고 아이콘
- 보조 문구: "Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요."

쓰지 않는 것: 이메일·비밀번호 입력, 회원가입 탭, 통계 카드, 후기, "핑거프린트" 표현.
