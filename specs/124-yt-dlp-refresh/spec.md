---
id: "124"
title: Dev YouTube 차단 대응 1단계 — yt-dlp·yt-dlp-ejs 갱신
status: Done
milestone: Post-MVP
domains: [ING]
prd: [FR-1]
depends_on: ["123"]
---

# 124 — yt-dlp·yt-dlp-ejs 갱신

담당 Claude(의존성 고정은 루트 파일이라 123-T1과 같이 Claude 태스크). 브랜치 `feature/song-suggestions`(123 Dev 스모크에 바로 필요해 같은 브랜치).

## 배경 (2026-12-26 Dev 실측)

123 배포 뒤 Dev에서 YouTube 분석이 "오디오를 가져올 수 없음"으로 실패했다. 로그는 `YouTube lookup: access`, yt-dlp 원문은
`Sign in to confirm you're not a bot`. 이전 릴리스 `c7948fc`도 같은 yt-dlp `2026.8.19`라 123 변경과 무관하다.

Dev VM(`tracksync-test`)에서 후보 이미지로 띄운 일회용 컨테이너(서비스 무변경)에서 공개 영상 5개를 비교했다.

| yt-dlp | 메타데이터 조회 성공 | 비고 |
|---|---|---|
| 2026.8.19 (현재 고정) | 1/5 | 나머지 4개 봇 확인 거절, node 챌린지 풀이 오류 |
| 2026.12.12 (최신, ejs 0.9.0 포함 zipapp) | 5/5 | 실제 오디오 다운로드 2/2 성공 |

사용자 결정(2026-12-26): 대응 순서 1(갱신) → 2(PO 토큰 제공기) → 3(전용 계정 쿠키). 이 스펙은 1단계만 한다.

## 요구사항

- R1. `yt-dlp`를 `2026.12.12`로 올린다(`pyproject.toml` 하한, `uv.lock`). `uv lock --upgrade-package yt-dlp`만 쓴다.
- R2. 백엔드 이미지의 `yt-dlp-ejs`를 yt-dlp `2026.12.12`가 요구하는 `0.9.0`으로 올린다(해시 고정 유지), 이미지 버전 확인도 `2026.12.12`.
- R3. 다른 의존성·코드는 바꾸지 않는다.

## 수용 기준

- AC-1. `uv.lock`의 yt-dlp가 `2026.12.12`이고 다른 패키지 버전은 그대로다.
- AC-2. Dockerfile이 `yt-dlp-ejs==0.9.0`(sha256 `26645e3c6ef8cf9fe1ecd99fbbc56c4e2571ee00d0e405bf042b8ceeed55659b`)과 버전 확인 `2026.12.12`를 쓰고, `tests/check_youtube_runtime.sh`가 통과한다.
- AC-3. 백엔드 전체 테스트·커버리지 100% 유지.
- AC-4 (Dev). 갱신 이미지로 Dev에서 YouTube 분석 1건이 오디오를 받는다(123 T12 스모크와 함께 확인).

미결 사항: 없음. 1단계로 안 풀리면 2단계(PO 토큰 제공기)를 새 스펙으로 연다.

## 검증 기록 (2027-01-01, 마무리)

- AC-1~AC-3: T1 커밋과 이후 CI(develop `abeedcb`이 들어간 PR #20 CI 실행 52996547050(커밋 `13e4e83`): 백엔드 단위·통합·e2e 통과, `Required test coverage of 100% reached. Total coverage: 100.00%`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, build, Playwright `56 passed`.). `tests/check_youtube_runtime.sh`는 Dev 이미지 빌드 때마다 통과.
- AC-4(Dev): 갱신 이미지로 12-26 `05bdb86` 분석이 오디오를 받았다. 이후 작업 4~8도 모두 다운로드 성공(봇 확인은 136 재시도로 넘김).

| AC | 결과 |
|---|---|
| AC-1~AC-3 | 통과 |
| AC-4 | 통과 |
