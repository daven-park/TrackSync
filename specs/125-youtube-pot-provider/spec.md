---
id: "125"
title: Dev YouTube 차단 대응 2단계 — PO 토큰 제공기(bgutil) 연결
status: Done
milestone: Post-MVP
domains: [ING]
prd: [FR-1]
depends_on: ["124"]
---

# 125 — PO 토큰 제공기 연결 (Dev 전용)

담당 Claude(설계·문서·Dev 운영), Codex(T1·T2). 브랜치 `feature/song-suggestions`.

## 배경

124(yt-dlp 2026.12.12) 뒤에도 Dev 앱 분석이 두 번 연속 `YouTube lookup: access`/`yt-dlp failed to download: access`(봇 확인)로 실패했다.
Dev VM IP는 Google Cloud 데이터센터 대역이라 YouTube가 자주 봇 확인을 요구한다. 같은 요청이 몇 분 뒤 통과하는 등 간헐적이다.

사용자 결정(2026-12-26): **A(PO 토큰 제공기)** 를 먼저 적용하고, 안 되면 D1(집 PC를 Tailscale 출구로)을 검토한다.

## 사전 실측 (Dev VM 일회용 컨테이너, 서비스 무변경, 2026-12-26)

| 확인 | 결과 |
|---|---|
| 공개 영상 8개 A/B | 기본 7/8, 제공기 8/8 (간헐이라 표본 작음) |
| 제공기 `brainicism/bgutil-ytdlp-pot-provider:2.0.2` | 사용자 `node`, `node build/main.js --host 0.0.0.0`, 포트 4416, `GET /ping` 200 (`{"server_uptime":…,"version":"2.0.2"}`) |
| 하드닝(`read_only`+`tmpfs /tmp`, `cap_drop ALL`, `no-new-privileges`, 256 MiB, 0.5 CPU, pids 128) | `/ping` 200, `POST /get_pot` 토큰 124자 생성, 메모리 114 MiB |
| 플러그인만 있고 제공기 없음(운영 경우) | yt-dlp 정상 동작(토큰 없이 진행) |
| 사용자 설정 `~/.config/yt-dlp/config` | 시스템 설정 `/etc/yt-dlp.conf`(`--js-runtimes node`)와 함께 읽힘. 단 Docker가 `~/.config`를 root 소유로 만들어 matplotlib 설정 폴더가 막힘 → T5에서 `~/yt-dlp.conf`로 옮김 |
| 사용자 설정 `~/yt-dlp.conf` (T5) | `User config "/home/tracksync/yt-dlp.conf"`로 읽힘, 제공기 `bgutil:http-2.0.2` 사용 가능 |

## 요구사항

- R1. 백엔드 이미지에 yt-dlp 플러그인 `bgutil-ytdlp-pot-provider==2.0.2`를 해시 고정으로 설치한다(운영 이미지에도 들어가지만 제공기가 없으면 동작에 영향 없음 — 위 실측).
- R2. Dev(`test` 대상)에만 제공기 서비스 `pot`을 추가하는 오버레이 `deploy/compose.youtube-pot.yaml`을 둔다. 공개 포트 없음, 하드닝 위 표 그대로.
- R3. Dev backend는 읽기 전용으로 마운트한 yt-dlp 사용자 설정으로 `base_url=http://pot:4416`을 쓴다. backend는 `pot`이 healthy일 때 뜬다.
- R4. `release-compose.sh`의 `test` 가지가 오버레이를 항상 붙인다. `production`은 바뀌지 않는다.
- R5. 앱 코드(`setlister`)는 바꾸지 않는다.

## 수용 기준

- AC-1. Dockerfile이 플러그인을 `--require-hashes`로 설치하고 이미지 빌드 때 버전 `2.0.2`를 확인한다. `tests/check_youtube_runtime.sh` 통과.
- AC-2. 오버레이 구조 테스트(contract 2절) 통과.
- AC-3. `tests/check_recognition_release.sh`에서 `test` 렌더는 `pot` 서비스와 backend 설정 마운트를 갖고, `production` 렌더는 둘 다 없다.
- AC-4. 백엔드 전체 테스트·커버리지 100% 유지.
- AC-5 (Dev). 배포 뒤 `pot` healthy, backend 안에서 yt-dlp가 제공기 토큰을 받는다(`pot` 로그에 생성 기록). 사용자 YouTube 분석 1건이 오디오를 받는다.
  안 되면 D1 검토로 넘어간다(이 스펙은 AC-5 결과를 기록하고 닫는다).

미결 사항: 없음.

## 구현 기록 (2026-12-26)

| 태스크 | 담당 | 커밋 | 검토 |
|---|---|---|---|
| T1 플러그인 해시 고정 설치 | Codex | `5998d83` | 계약 1절 일치, 범위 검사 통과, 고친 횟수 0 |
| T2 Dev 오버레이 | Codex | `490152c` | 계약 2~5절 일치, 범위 검사 통과, 고친 횟수 0 (첫 인계가 Codex 터미널에 들어가지 않아 한 번 다시 보냄) |
| T3 문서 | Claude | 이 커밋 | `deploy/README.md` Dev 수동 릴리스·PO 토큰 제공기·123 번들 반입 방식(b)·Terraform 차이 |

로컬 VERIFY(Codex 보고): ruff·format·mypy 통과, pytest 3005 passed·5 skipped, 커버리지 100%, `check_youtube_runtime.sh`·`check_recognition_release.sh` 통과.
남은 것: T4(Dev 배포·AC-5).

## 검증 기록 (2027-01-01, 마무리)

- AC-1~AC-4: T1·T2 커밋과 이후 CI(develop `abeedcb`이 들어간 PR #20 CI 실행 52996547050(커밋 `13e4e83`): 백엔드 단위·통합·e2e 통과, `Required test coverage of 100% reached. Total coverage: 100.00%`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, build, Playwright `56 passed`.), `check_recognition_release.sh` 통과.
- AC-5(Dev, 2027-01-01 확인): `tracksync-pot-1`(bgutil 2.0.2) healthy. 백엔드 안 `yt-dlp -v`가 `PO Token Providers: bgutil:http-2.0.2 (external)`를 쓰고 설정 `youtubepot-bgutilhttp:base_url=http://pot:4416`을 읽는다.
  `pot` 서버는 기본 로그에 토큰 생성 줄을 남기지 않아 **생성 기록은 확인 못 함**. 사용자 분석은 12-26부터 작업 8까지 오디오를 받았다.
- 결과: 제공기만으로 봇 확인이 사라지지는 않았다(작업 7·8에서 봇 확인 → 136 재시도로 통과). 근본 대책은 D1 대신 이슈 #18(집 회선)로 넘긴다. 2027-01-01 추가 확인: yt-dlp 2026.12.12가 고르는 클라이언트(`tv_samsung`·`visionos`)는 PO 토큰을 요청하지 않아 제공기가 실제로 쓰이지 않는다 → 이슈 #22.

| AC | 결과 |
|---|---|
| AC-1~AC-4 | 통과 |
| AC-5 | 부분 통과 — healthy·제공기 등록·분석 다운로드 확인, 토큰 생성 로그는 확인 못 함 |
