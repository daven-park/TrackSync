---
id: "040"
title: 검수 검색 국가 대체와 YouTube 음원 출처
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-10]
depends_on: ["039"]
---

# 040 검수 검색 국가 대체와 YouTube 음원 출처

## 배경

039는 iTunes의 선택 country만 검색했다. 실제 로그의 관객이 될게/iu KR 응답은200 results0이며
같은 검색 US에는 IU I stan U/곡 목록이 있다. 검색 국가의0건을 곡 부재로 오해하게 했다.
사용자는 검색 방식 설명과 필요시 공식 YouTube/YouTube Music 음원 존재로 추가하도록 요청했다.
yt-dlp metadata 검색에서 IU의 _ZfT3M6ZKEM을 찾았고 Lookup의 track/artist/Provided to YouTube/Auto-generated를 확인했다.

## 요구사항

- R1(FR-16): iTunes 선택 국가가0건이고 US가 아니면 US도 검색하고 실제 응답 국가·시도 목록을 표시한다. 오류는0건으로 바꾸지 않는다.
- R2(FR-16): 같은 제목/가수로 YouTube metadata 검색을 명시적으로 실행하고 제목·채널·길이·출처 표기·원본/뮤직 링크를 보여준다.
- R3(FR-16,NFR-10): 선택 video ID를 서버에서 다시 조회한다. 유통 음원 표기 또는 인증채널+공식/VEVO 채널명의 후보만 등록하며
  인증 badge나 영상 제목 Official만으로 공식임을 확정하지 않는다. 실제 곡 일치는 사용자가 선택한다.
- R4(NFR-04,NFR-10): 새 metadata만 별도 내구성 저장·출처 SHA·조회 조건/오류·version을 export/MLflow에 연결하고 기존039 파일/action/400곡/83후보를 유지한다.
- R5(FR-16): 새 YouTube ID를 교정에 쓰고 재시작 후 재사용한다. 오류/없음/지연취소/부분실패/375px·영상 보존을 유지한다.

## 수용 기준

|AC|Given/When/Then|R|티어|
|---|---|---|---|
|AC-1|KR 검색0건이면 US 결과·실제US로 Lookup, provider오류는502|R1|합성HTTP/실제조회|
|AC-2|곡/가수 검색 시 YouTube 후보/출처/링크·없음/오류를 구분|R2|unit/HTTP/브라우저|
|AC-3|선택ID Lookup 후 음원 출처 기준·invalid/unverified/private/live 차단·중복 재사용|R3|unit/합성실행|
|AC-4|추가/판정/export/MLflow·재시작에 새ID/출처/version·pending을 유지하고 원본SHA가 같다|R4,R5|unit/합성HTTP/보존검사|
|AC-5|브라우저 실제 검색/추가·상태/오류/취소·같은iframe·라이트/다크375|R2,R5|브라우저|

## 범위와 미결 사항

로컬 검수 metadata 도구만 확장한다. 학습/레퍼런스 취득/인덱스 변경/020/021은 범위 밖이다.
미결 사항: 없음. 공식 후보는 자동 정답이 아니며 사용자 선택과 source evidence로 기록한다.

## 검증 기록

미실행.
