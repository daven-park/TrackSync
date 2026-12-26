# 와이어프레임 기능 분석

원본: [docs/design/wireframes/](design/wireframes/) (Stitch, 4개 화면 × 다크/라이트). 화면에 보이는 모든
요소를 기능 단위로 뽑아 **도메인**과 **분류**를 붙이고, 각 기능을 어느 스펙이 맡는지 연결한다.
화면 범위의 최종 기준은 [DESIGN.md 11장](../DESIGN.md#11-ui-설계)이고, 이 문서는 그 근거 목록이다.

## 분류 기준

| 분류 | 뜻 |
|---|---|
| **MVP** | 지금 스펙으로 정의되어 바로 구현 가능 |
| **MVP·ML** | MVP에 포함되지만 ML/DL 모델이 필요 — 모델이 정해질 때까지 구현 보류 |
| **Post-MVP** | 쓸모 있지만 MVP 이후. 스펙 없음 |
| **제외** | 만들지 않음 (사유 기재) |

## 도메인

| 코드 | 도메인 | 계약 |
|---|---|---|
| IDN | 인증·사용자 | [identity.md](contracts/domains/identity.md) |
| ING | 수집(작업·청크) | [ingestion.md](contracts/domains/ingestion.md) |
| TRK | 트랙리스트 | [tracklist.md](contracts/domains/tracklist.md) |
| EXP | 내보내기 | [export.md](contracts/domains/export.md) |
| SEG | 구간 분류 | [segmentation.md](contracts/domains/segmentation.md) |
| REC | 곡 인식 | [recognition.md](contracts/domains/recognition.md) |
| UI | 화면 공통(셸·테마) | 각 스펙의 contract.md |
| BIL | 요금제·결제 | Post-MVP — 계약 없음 |

## 기능 목록

### 공통 셸 (모든 화면)

| ID | 기능 | 도메인 | 분류 | 스펙 | 비고 |
|---|---|---|---|---|---|
| W-01 | 사이드바: 로고 + "업로드 & 분석" / "분석 결과" 메뉴 | UI | MVP | [006](../specs/006-app-shell/) | |
| W-02 | 사이드바: "요금제 & 멤버십" 메뉴 | BIL | Post-MVP | — | 결제와 함께 |
| W-03 | 사이드바: "실시간 스트림 모니터" | — | 제외 | — | 스코프는 VOD 다시보기. 실시간은 캐싱·처리 모델이 다르다(DESIGN.md 5장) |
| W-04 | AI 할당량 게이지 (8.4 / 15 hrs) | BIL | Post-MVP | — | 사용량 과금 도입 시 |
| W-05 | PRO 업그레이드 버튼 (사이드바·상단바) | BIL | Post-MVP | — | |
| W-06 | 엔진 상태 배지 ("음악 인식 엔진 활성화", "AI 엔진 v2.4 가동중") | — | 제외 | — | 실제 상태를 반영하지 않는 장식 |
| W-07 | 알림 벨 | ING | Post-MVP | — | 작업 완료 알림으로 쓸 만함 |
| W-08 | 상단바: 사용자 이름·이메일 | IDN | MVP | [006](../specs/006-app-shell/) | 이메일만 (OAuth scope가 `openid email`) |
| W-09 | 상단바: 아바타, 플랜 이름 | IDN·BIL | Post-MVP | — | 아바타는 `profile` scope 필요 |
| W-10 | 로그아웃 (와이어프레임엔 없음, 필요) | IDN | MVP | [006](../specs/006-app-shell/) | 기존 로그인 화면의 로그아웃을 상단바로 이동 |
| W-11 | 다크/라이트 테마 | UI | MVP | [006](../specs/006-app-shell/), [122](../specs/122-theme-toggle/) | 처음엔 OS 설정을 따른다. 상단바 오른쪽 맨 앞 토글과 설정의 “화면 테마” 카드에서 바꾸며, 브라우저의 `tracksync-theme`에 기억한다. |

### 로그인 (`login-*.png`)

| ID | 기능 | 도메인 | 분류 | 스펙 | 비고 |
|---|---|---|---|---|---|
| W-12 | 좌측 소개 패널 (카피) | UI | MVP | [008](../specs/008-login-page/) | "핑거프린트" 표현과 수치는 문구 원칙대로 수정 |
| W-13 | 통계 카드 (99.8%, 2,500+) | — | 제외 | — | 실제 데이터 아님 |
| W-14 | 크리에이터 후기 카드 | — | 제외 | — | 실제 후기 아님 |
| W-15 | "Google / YouTube 계정으로 계속하기" | IDN | MVP | [008](../specs/008-login-page/) | 기존 OAuth |
| W-16 | 로그인/회원가입 탭, 이메일·비밀번호, 로그인 유지, 비밀번호 찾기 | IDN | 제외 | — | Google OAuth 단일 (DESIGN.md 7장) |
| W-17 | 회원가입 시 채널명/닉네임 입력 | IDN | Post-MVP | — | 프로필 기능 |
| W-18 | 이용약관·개인정보처리방침 링크 | IDN | Post-MVP | — | **공개 출시 전 필수** |
| W-19 | "무료 3회 분석 제공" | BIL | Post-MVP | — | |

### 업로드 & 분석 (`upload-*.png`, 라우트 `/`)

| ID | 기능 | 도메인 | 분류 | 스펙 | 비고 |
|---|---|---|---|---|---|
| W-20 | 히어로 카피 | UI | MVP | [009](../specs/009-upload/) | "1분 만에", "보컬 핑거프린팅"은 쓰지 않음 |
| W-21 | 통계 (오늘 추출 곡 수, 평균 인식 정확도) | ING·REC | Post-MVP | — | 실제 집계가 생긴 뒤 |
| W-22 | 입력 탭: YouTube 링크 / 파일 업로드 | ING | MVP | [009](../specs/009-upload/) | |
| W-23 | YouTube URL 입력 + 분석 시작 | ING | MVP | [009](../specs/009-upload/) | |
| W-24 | URL 붙여넣기 버튼 | UI | Post-MVP | — | 편의 기능 (클립보드 권한) |
| W-25 | "최근 내 라이브 가져오기" | ING | Post-MVP | — | YouTube Data API + 채널 연결 필요 |
| W-26 | "치지직 / 트위치 VOD 지원 예정" | ING | Post-MVP | — | Twitch 확장(DESIGN.md 8장) |
| W-27 | "스마트 가창 구간 사전 감지기" 토글 | SEG | 제외 | — | 구간 분류는 항상 도는 파이프라인 단계라 끌 이유가 없다 |
| W-28 | 파일 드래그 앤 드롭 영역 + "파일 찾기" | ING | MVP | [009](../specs/009-upload/) | |
| W-29 | 지원 포맷·최대 용량 안내 | ING | MVP | [009](../specs/009-upload/) | 실제 한도 500MB로 표기 (와이어프레임의 10GB 아님) |
| W-30 | AI 모델 설정 (표준 / Pro 하이퍼 사운드) | BIL·SEG | Post-MVP | — | 처리 등급은 요금제와 묶임 |
| W-31 | "GPU 인스턴스 전용 할당됨", "멤버십 옵션 관리" | BIL | Post-MVP | — | |
| W-32 | 최근 작업 목록 표 | ING | MVP | [010](../specs/010-job-history/) | |
| W-33 | 행: 썸네일 | ING | Post-MVP | [028](../specs/028-video-thumbnail-channel/) | yt-dlp `thumbnail`로 가능 |
| W-34 | 행: 제목, 제출 시각, 작업 ID | ING | MVP | [010](../specs/010-job-history/) | ID는 `jobId` (와이어프레임의 `#TRK-8821` 형식은 표시용) |
| W-35 | 행: 플랫폼 배지 (YouTube / 로컬 파일) | ING | MVP | [010](../specs/010-job-history/) | `platform` ([005](../specs/005-video-metadata/)) |
| W-36 | 행: 상태 "분석 완료 — N곡 추출됨" | ING·TRK | MVP | [010](../specs/010-job-history/) | 곡 수 = 트랙 수 |
| W-37 | 행: 상태 "정확도 99.8% · AI 마커 생성 완료" | REC | MVP·ML | — | 곡 인식 이후 |
| W-38 | 행: "분석 중 68%" + 단계명 + 진행 바 | ING | MVP | [010](../specs/010-job-history/) | 완료/전체 청크 |
| W-39 | 행: "대기열 순번 1번" | ING | Post-MVP | — | 큐 도입(Celery) 이후 의미 있음 |
| W-40 | 행: 방송 길이 | ING | MVP | [010](../specs/010-job-history/) | `durationSeconds` |
| W-41 | 행: 분석 소요 시간 / 예상 남은 시간 | ING | Post-MVP | — | 측정 데이터가 쌓인 뒤 |
| W-42 | 행: "결과 보기" | UI | MVP | [010](../specs/010-job-history/) | 행 클릭 |
| W-43 | 행: "우선 분석 요청" | BIL | Post-MVP | — | |
| W-44 | "총 N건" 카운트 | ING | MVP | [010](../specs/010-job-history/) | |
| W-45 | "5초마다 자동 동기화" | ING | MVP | [010](../specs/010-job-history/) | 진행 중인 작업이 있을 때만 |
| W-46 | "전체 히스토리" 페이지 | ING | Post-MVP | — | 홈은 최근 20건 |
| W-47 | 하단 안내 "00:00 곡명 - 아티스트 형식으로 복사됩니다" | EXP | MVP | [010](../specs/010-job-history/) | ⚠️ 결과 화면 형식(`아티스트 - 곡명`)과 반대. 결과 화면 쪽으로 통일 |
| W-48 | "남은 Pro 가속 크레딧" | BIL | Post-MVP | — | |

### 분석 결과 (`result-*.png`, 라우트 `/jobs/[jobId]`)

| ID | 기능 | 도메인 | 분류 | 스펙 | 비고 |
|---|---|---|---|---|---|
| W-49 | 처리 중 진행 상태 (와이어프레임엔 완료 상태만 있음, 필요) | ING | MVP | [011](../specs/011-job-progress/) | 4초 폴링 |
| W-50 | 헤더: 제목, 플랫폼 배지, 분석 완료 시각 | ING | MVP | [011](../specs/011-job-progress/) | |
| W-51 | 헤더: 썸네일, 채널명 | ING | Post-MVP | [028](../specs/028-video-thumbnail-channel/) | yt-dlp `thumbnail`/`uploader` |
| W-52 | 헤더: 총 N곡, 총 가창시간 | TRK | MVP | [013](../specs/013-track-editor/) | 가창시간 = 끝 시각이 있는 트랙 길이 합 |
| W-53 | 헤더: 인식 신뢰도 | REC | MVP·ML | — | |
| W-54 | 헤더: "타임스탬프 바로복사" | EXP | MVP | [014](../specs/014-comment-export/) | 미리보기의 복사와 같은 동작 |
| W-55 | 헤더: 공유 / 공유 링크 | — | Post-MVP | — | 공개 링크 = 권한 모델 확장 필요 |
| W-56 | 영상 플레이어 + 재생 동기화 + NOW PLAYING 오버레이 | UI | Post-MVP | [029](../specs/029-video-player-sync/) | YouTube IFrame. 업로드 파일은 처리 후 삭제라 플레이어 없음 |
| W-57 | "Stems: Vocal & Inst Separation OK" | REC | Post-MVP | — | 보컬 분리(DESIGN.md 3장 ①) 이후 |
| W-58 | 전체 파형 + 감지 구간 시각화 | SEG | Post-MVP | — | 단, **범례 3분류는 구간 라벨 체계에 반영** (아래 참고) |
| W-59 | 클릭으로 해당 곡 시점 이동, 줌 | UI | Post-MVP | [029](../specs/029-video-player-sync/)(클릭 이동만, 줌은 범위 밖) | 플레이어 필요 |
| W-60 | 요약 통계: BGM/음악 비율 · 스피치 비율 | SEG | Post-MVP | — | 구간 분류 결과로 계산 가능 |
| W-61 | 요약 통계: 평균 인식 시간, MR 분리율 | REC | 제외 | — | 사용자에게 의미 없는 내부 지표 |
| W-62 | 요약 통계: 저작권 상태 "안전 (23/23)" | — | 제외 | — | 판단 근거가 없고 법적 오해 소지 |
| W-63 | 내보내기 포맷 선택 (`[00:00] 가수 - 제목` / `00:00 제목 / 가수` / Markdown / CSV) | EXP | Post-MVP | — | MVP는 기본 포맷 1개 + CSV 다운로드. 선택기는 이후 |
| W-64 | "유튜브 댓글용 타임스탬프 전체 복사" + 완료 토스트 | EXP | MVP | [014](../specs/014-comment-export/) | |
| W-65 | TXT/CSV 다운로드 | EXP | MVP | [014](../specs/014-comment-export/) | |
| W-66 | 직접 곡 추가 | TRK | MVP | [013](../specs/013-track-editor/) | |
| W-67 | 곡 검색·필터 | TRK | Post-MVP | — | |
| W-68 | 트랙 행: 시작 시각, 길이 | TRK | MVP | [013](../specs/013-track-editor/) | 길이는 끝 시각이 있을 때만 |
| W-69 | 트랙 행: 곡명, 아티스트 | TRK | MVP | [013](../specs/013-track-editor/) | |
| W-70 | 트랙 행: 신뢰도 배지 | REC | MVP·ML | — | 수동 트랙은 신뢰도 없음 → 표시 안 함 |
| W-71 | 트랙 행: 장르, 키(Key) | REC | Post-MVP | — | 메타데이터 보강·키 추정 |
| W-72 | 트랙 행: 수정 / 삭제 | TRK | MVP | [013](../specs/013-track-editor/) | |
| W-73 | 트랙 행: 재생 버튼, "재생 중" 하이라이트 | UI | Post-MVP | [029](../specs/029-video-player-sync/)(하이라이트만, 별도 재생 버튼은 범위 밖) | 플레이어 필요 |
| W-74 | 유튜브 댓글 포맷 미리보기 | EXP | MVP | [014](../specs/014-comment-export/) | |
| W-75 | 미리보기의 곡 아닌 챕터 줄 ("00:00 🎙️ 라이브 시작 및 오프닝") | TRK·EXP | Post-MVP | — | 트랙에 "챕터" 종류 추가 필요. **우선순위 높은 후보** |
| W-76 | 트랙 메모 ("(감동 레전드 구간 😭)") | TRK·EXP | Post-MVP | [026](../specs/026-track-note/) | `Track.note` 추가로 구현 |
| W-77 | 미리보기 하단 서명 줄 ("✨ TrackSync AI …") | EXP | 제외 | — | 사용자 댓글에 홍보 문구를 강제하지 않는다 |
| W-78 | "유튜브 자동 링크 태그 호환" 안내 | EXP | MVP | [014](../specs/014-comment-export/) | |
| W-79 | 노래 구간 자동 탐지 → 곡명 빈 트랙 후보 | SEG | MVP (파이프라인) / MVP·ML (분류기) | [015](../specs/015-segment-pipeline/) | [018](../specs/018-panns-classifier/)에서 PANNs CNN14 구현 |
| W-80 | 곡명·아티스트 자동 채움 | REC | MVP·ML | — | |
| W-81 | 기계 결과를 사용자가 고친 기록 (와이어프레임엔 없음, 3장 전략) | TRK | MVP | [016](../specs/016-correction-log/) | 정정 데이터 |

### 요금제 (`pricing-*.png`)

| ID | 기능 | 도메인 | 분류 | 비고 |
|---|---|---|---|---|
| W-82 | 플랜 카드 3종, 월/연 결제 토글, 7일 무료 체험 | BIL | Post-MVP | |
| W-83 | 상세 기능 비교표 | BIL | Post-MVP | 정확도·처리 속도 수치는 실측 전엔 쓰지 않음 |
| W-84 | FAQ, 환불 보장, 결제 수단, 엔터프라이즈 문의 | BIL | Post-MVP | |

## 와이어프레임에서 확정한 설계 결정

- **구간 라벨 체계**: 파형 범례의 "완곡 가창 / 짧은 허밍·후렴 / 대화·소통"을 그대로 라벨로 쓴다 →
  `singing`(완곡 가창) / `humming`(짧은 허밍·후렴) / `talk`(대화·소통) + 원곡 재생용 `bgm`. 트랙 후보는
  `singing`에서만 만든다 ([segmentation.md](contracts/domains/segmentation.md)).
- **댓글 포맷 통일**: 결과 화면 형식 `시작시각 아티스트 - 곡명`을 기준으로 하고, 업로드 화면 하단 안내도 이에
  맞춘다 (W-47).
- **용량 표기**: 실제 한도 500MB를 표기한다 (W-29). 10GB·포맷별 한도는 요금제와 함께.

## 집계

| 분류 | 개수 |
|---|---|
| MVP | 35 (W-79의 파이프라인 포함) |
| MVP·ML | 4 (W-37, W-53, W-70, W-80) + W-79의 분류기 |
| Post-MVP | 36 |
| 제외 | 9 |
| 합계 | 84 |
