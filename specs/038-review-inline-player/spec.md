---
id: "038"
title: 간편 검수 화면의 인라인 영상 재생
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-08, NFR-09]
depends_on: ["037"]
---

# 038 간편 검수 화면의 인라인 영상 재생

## 배경

사용자는037 검수 화면에서 영상이 보이지 않는다며 iframe으로 바로 표시하라고 요청했다.
현재 scripts/assist_037.html은 버튼 클릭 후에만 iframe을 만들며 실제 YouTube 영상의 unavailable 화면을 재현했다.
공개·임베드 허용 영상이 공식 IFrame API 진단 화면에서는 ready/PLAYING까지 도달했다.
썸네일/iframe 생성만으로 재생 성공을 주장하지 않고 실제 player state/시간 진행을 확인한다.

## 요구사항

- R1. 검수 항목을 열면 공식 YouTube iframe을 즉시 표시한다. 자동 소리 재생은 하지 않고 재생은 사용자 동작으로 시작한다. (FR-16,NFR-08)
- R2. YouTube IFrame API와 실제 origin/widget_referrer·referrer policy로 플레이어를 연결하고,
  ‘해당 구간 재생’은 preview 시작/끝을 사용한다. 다음 항목에서 이전 플레이어/지연 callback을 정리한다. (FR-16)
- R3. API 로딩/준비/재생/자동재생 차단/오류 상태를 한국어로 표시한다. 실패 시 재연결/원본 링크를 제공하고
  외부 제한을 재생 성공으로 표시하지 않는다. (NFR-08)
- R4. 기존 판정/자료/MLflow 계보를 보존하고 재생으로 자동 판정을 기록하지 않는다. 원본 오디오를 다시 보존하거나 프록시하지 않는다. (FR-16,NFR-04)
- R5. 데스크톱·모바일375px·라이트/다크에서 플레이어가 보이며 최소200px 높이를 확보한다. polling/곡 검색이 재생을 초기화하지 않는다. (NFR-09)
- R6. 동일 영상/공식 API가127.0.0.1 origin에서는150, localhost origin에서는PLAYING인 것을 재현했다.
  기본 문서는 localhost로 연결하며 두 loopback origin의 유효 판정을 허용하고 다른 origin은 거절한다.
  기존036 상세 화면은127.0.0.1 origin으로 연결해 저장 키의 출처를 유지한다. (FR-16)

## 수용 기준

| ID | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | 항목을 열면 버튼 클릭 전에 iframe이 보이고 muted autoplay 없이 준비된다 |R1|실제 브라우저|
| AC-2 | 구간 재생을 누르면 실제 영상이 preview 시작 시각에서 PLAYING/시간 진행하고 구간 끝에서 정지·다음 항목에 이전 재생이 남지 않는다 |R2|실제/합성 브라우저|
| AC-3 | API 실패·player 오류·autoplay 차단에서 안내/재연결/원본 링크가 동작하며 로딩을 성공으로 오인하지 않는다 |R3|합성 실행/실제 브라우저|
| AC-4 | 검수 저장과 자료 역할은 유지되고 재생 시험이 실제 사람 판정을 생성하지 않는다 |R4|HTTP/원본 해시 대조|
| AC-5 |375px·테마 및 polling 후에도 플레이어/입력이 유지된다 |R5|브라우저|
| AC-6 |127 root는 localhost로 redirect되고 localhost root/API·두 loopback POST만 허용, 외부 Origin403·legacy127 저장 출처를 유지한다 |R6|합성 HTTP/브라우저|

## 범위

037 실험용 검수 HTML/로컬 실험 서버의 플레이어·loopback 연결만 수정한다. 앱 frontend/API/DB/모델/학습/원본 음원 저장은 범위 밖이다.
YouTube가 비공개/임베드 금지/로그인을 요구하는 영상의 제한을 우회하지 않는다.

## 미결 사항

없음.

## 검증 기록

미실행.
