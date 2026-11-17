---
id: "036"
title: 독립 청취 라벨 검수와 평가 입력 봉인
status: In Progress
milestone: M4
domains: [REC, SEG]
prd: [FR-14, FR-15, NFR-04, NFR-10]
depends_on: ["034", "035"]
---

# 036 독립 청취 라벨 검수와 평가 입력 봉인

## 배경

사용자는 독립 라벨 검수→실제 SEG 기반 평가→020 서비스 연결의 세 단계를 요청했다.
새 공개영상3개62챕터는 현재 모두 unreviewed다. 챕터 제목이나 기존 모델 예측을 정답으로 승격하면
034 감사에서 지적한 편향을 되풀이한다. 현재 에이전트 도구는 방송 오디오 직접 청취를 지원하지 않는다.
036은 사람이 원본 영상을 재생해 검수할 화면과 입력 검증/봉인 도구를 완성한다.
실제 검수 완료·서비스 성능 검증·020 연결은 별개의 후속 게이트이며 도구 완료로 대체하지 않는다.

## 요구사항

- R1. 기존 candidate metadata·chapter 경계·400곡 카탈로그로 검수 packet을 만들고 입력 SHA와 packet SHA를 기록한다.
  예측·유사도·SEG 후보를 포함하지 않는다. 3개 영상은 개발 영상과 겹치지 않아야 한다. (FR-14, FR-15)
- R2. 사람은 챕터를 여러 구간으로 나눠 singing/talk/bgm/uncertain을 기록한다.
  singing은 catalog_song/out_of_catalog/unresolved를 명시한다. 토크/BGM은 not_applicable이다.
  NONE과 곡명을 못 정한 상태를 구별하고 uncertain/unresolved의 명시적 제외량을 보존한다. (FR-14, FR-15, NFR-10)
- R3. 필수 검수자·시간·독립 청취 선언·모델 예측 미열람 선언과 모든 챕터의 연속된 구간 범위를 검증한다.
  미검수·누락/중복·겹침/공백·범위 이탈·없는 catalog ID·부적절한 target·packet 불일치는 봉인을 거절한다. (FR-15, NFR-10)
- R4. 검수 화면은 원본 YouTube 시각 링크·카탈로그 수동 검색·구간 편집·초안 저장/불러오기를 제공한다.
  제목에서 정답을 자동 생성하지 않는다. 실제 오디오 청취 확인은 사람이 선언하며 자동 증명이라고 표시하지 않는다. (FR-14, FR-15)
- R5. 봉인 CLI는 검증 통과 후 입력 bytes를 해시별 보존하고 검수자/시간/선언/자료 hash와 예외 구간을 manifest로 남긴다.
  원본 카탈로그/후보/라벨은 수정하지 않고 오디오·비밀을 저장하지 않는다. MLflow에는 검수 입력 등록 run으로 구별한다. (NFR-04, NFR-10)
- R6. 후속 평가의 역할·거리·실제 SEG·분모·test 단일 사용·020 결정 게이트를 문서화한다.
  라벨을 받기 전 새 방송의 인식 점수를 조회하지 않고 독립 성능이나 서비스 연결 완료를 주장하지 않는다. (FR-14, FR-15, NFR-10)

## 수용 기준

| ID | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | Given 명시적 청취 검수와 catalog/챕터, When 검증, Then 유효 자료의 안정적 digest를 내고 NONE/uncertain을 구분한다 | R2,R3 | unit |
| AC-2 | Given 미검수/예측열람/변경packet/빠진 챕터/공백·겹침/불법 target·ID, When 검증, Then 봉인 거절이다 | R2,R3 | unit |
| AC-3 | Given 기존3영상·400곡, When packet 생성, Then62개 챕터·자료 SHA를 보존하고 예측/자동정답은 없다 | R1 | 실행 확인 |
| AC-4 | Given 검수 화면, When 초안 편집/수동곡선택/구간추가·삭제/저장·불러오기, Then 입력을 보존하며 실패 JSON은 오류를 보여준다 | R4 | 브라우저 실행 확인(합성 fixture) |
| AC-5 | Given 합성 검수 JSON, When seal, Then source bytes/packet/hash/manifest를 보존하고 미검수 실제62개는 봉인할 수 없다 | R5 | 실행 확인(합성 fixture, 실제 성능과 분리) |
| AC-6 | Given 후속 프로토콜·실제 검수 화면, Then calibration/test 역할과 검수 의존을 명시하고 현재 미검수0/62 상태가 표시된다 | R6 | 문서/실행 확인 |

## 범위

별도 scripts 검수 도구이며 TrackSync 앱 API/DB/프론트/의존성은 변경하지 않는다.
036 Done은 도구 완료다. 사람이 제출하지 않은 검수 기록·reviewer·시각을 만들어내지 않는다.
미검수 라벨을 사용한 모델 평가·020/021 자동 구현·외부 LLM 호출은 하지 않는다.
실제 라벨 검수자는 사용자 답변/검수 입력으로 정한다. 검수자 부재는 후속 실행의 입력 대기이며 도구 설계의 미결 사항은 아니다.

## 미결 사항

없음. 검수·서비스 승인에 필요한 입력은 후속 단계 게이트로 관리한다.

## 계약

[contract.md](contract.md). 앱 ERD/도메인 포트 변경 없음.

## 검증 기록

미실행.
