---
id: "039"
title: 검수 중 온라인 곡 검색과 추가
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-08, NFR-10]
depends_on: ["037", "038"]
---

# 039 검수 중 온라인 곡 검색과 추가

## 배경

사용자는 들린 곡이 기존 목록에 없을 때 검색해서 추가하도록 요청했다.
현재 chooser는 config.catalog400개만 검색하며 ReviewStore.save도 그 ID만 허용한다.
기존 ItunesClient/공개 Search·Lookup API를 활용해 사용자가 고른 곡을 별도 추가 목록에 보존한다.

## 요구사항

- R1. 곡명·가수 자유 검색과 US/KR/JP store 선택을 제공한다. 명시적 검색 버튼으로 최대20곡의
  제목·가수·앨범·길이·프리뷰 유무를 보여주며 검색중/없음/실패를 구분한다. (FR-16,NFR-08)
- R2. 선택한 provider ID를 서버에서 Lookup으로 다시 확인한 뒤 metadata를 추가한다.
  같은 track ID가 기존 seed 별칭 ID 또는 추가 목록에 있으면 그 ID를 재사용한다. 브라우저의 임의 제목은 신뢰하지 않는다. (FR-16,NFR-10)
- R3. 새 곡은 현재 항목 교정과 이후 지역 목록 검색에 즉시 사용한다. 추가와 판정 저장은 각각 내구성 있게 기록하고
  추가 성공/판정 실패도 구분한다. 현재 영상 재생/검수 기록/legacy는 보존한다. (FR-16,NFR-08)
- R4. 추가 metadata는 등록 대기 상태로 저장하며 자동 인식에 이미 반영된 것처럼 표시하지 않는다.
  고정400곡 catalog/config/reference/query/기존 scores를 변경하지 않고 학습/재임베딩은 하지 않는다. (NFR-04,NFR-10)
- R5. provider 응답 bytes/hash/URL/시각과 선택 metadata·추가 시각·base SHA·파생 catalog version을 보존한다.
  export/MLflow action artifact에 새 곡 metadata와 원래400곡 포함 여부를 연결한다. (FR-16,NFR-10)
- R6. malformed/위조 입력·외부 Origin·provider 장애를 처리하고, 오류를 검색 결과0개/정답으로 기록하지 않는다.
  원본 음원은 다운로드하지 않는다. (NFR-04,NFR-10)

## 수용 기준

|ID|Given / When / Then|R|티어|
|---|---|---|---|
|AC-1|유효/빈/잘못된 검색 입력에서 검증하고 명시적 iTunes song 검색 결과와 오류/없음을 구분한다|R1,R6|unit/합성HTTP/실제조회|
|AC-2|선택 ID lookup 후 새 곡을 보존하고 기존 seed/추가 track ID는 중복 없이 재사용한다|R2|unit/합성HTTP|
|AC-3|새 곡 추가 후 교정/재시작/기록 수정·검색이 동작하고 부분 실패/이전 영상 상태를 보존한다|R3|브라우저/HTTP|
|AC-4|추가 곡은 registration_pending이며 고정400곡/83후보/기존 입력은 그대로이고 자동 정확도/학습을 주장하지 않는다|R4|unit/hash대조/UI|
|AC-5|provider response와 추가 목록·version·action metadata가 export/MLflow에 연결되어 새 target을 해석할 수 있다|R5|합성실행/원본대조|
|AC-6|위조 body/미지원국가/unknown ID/외부Origin/provider 오류를 거절하고 실패를 보존한다|R6|unit/합성HTTP|

## 범위

실험용039 metadata 추가/검색과 기존037/038 검수 도구 연결이다. 앱 DB/API/프론트·020/021·모델/인덱스 재빌드는 범위 밖이다.
자동 인식에 반영하려면 별도 레퍼런스 취득/임베딩/인덱스 버전 검증이 필요하다. 새 metadata는 assisted_review다.

## 미결 사항

없음. 기존 provider iTunes, 기본 US·선택 KR/JP, 제목/가수/앨범을 사용자가 보고 선택한다.

## 검증 기록

미실행.
