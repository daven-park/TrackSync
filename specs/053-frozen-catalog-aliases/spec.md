---
id: "053"
title: 동결 제공자 표기로 검수 검색 누락 방지
status: In Progress
milestone: M4
domains: [REC, UI]
prd: [FR-16, NFR-04, NFR-10]
depends_on: ["048", "052"]
---

현재 review_search는 packet의 canonical title/artist만 검색한다. 같은 ID의 동결 제공자 metadata에
다른 언어 표기가 있어도 결과가 없어 목록 밖으로 잘못 선언할 수 있다. 052 준비 중 발견했다.
별칭은 전체 catalog에 동일한 규칙으로 적용하고 청취 구간·모델 점수·라벨과 연결하지 않는다.

- R1(FR-16): ID가 같은 제공자 제목/가수를 검색에 보충하되 canonical ID/title/artist와 명시 선택을 유지한다.
- R2(NFR-04): 047 동결 reference-plan의 정확한 trackId만 사용하며 추측·번역·새 온라인 검색은 하지 않는다.
- R3(NFR-10): 별칭은 읽기 전용 metadata 도움이다. packet/라벨/모델/참조/점수/현재 성능을 바꾸지 않는다.
- R4(FR-16): SHA로 packet·원문·producer에 묶인 별도 sidecar를 만들고 loopback 검색에서 검증해서 읽는다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 같은ID 한글/영문 별칭 검색시 canonical 결과를 중복 없이 반환, 기존 철자/limit/순서 유지, 외부ID 거절 | R1 | unit |
| AC-2 | 동결 plan 준비시 정확한 trackId만 연결, 지원없는 항목 제외근거 보존, 입력/출력SHA·재사용/변조 거절 | R2,R4 | 합성/실자료 I/O |
| AC-3 | sidecar 있는 loopback 검색은 별칭 지원·실제 판정0 유지, 없으면 기존검색, 변조시 시작 거절·private404/Host403 유지 | R1,R3,R4 | e2e/실자료HTTP |
| AC-4 | 기존 간편검수에서 별칭 검색 후 자동선택 없음, 실제 저장 없음, E/F 증거·원본199파일 불변 | R3 | 합성DOM/Orca/실자료 I/O |

미결 사항: 없음.
DB/제품API/schema44/ReviewPacket 변경 없음. 별칭은 곡 존재/청취 정답/같은 음원 버전이라는 새 판단이 아니다.
실제052 판정은 사용자가 한다. 봉인 전 추론·threshold보정·독립 평가·020/021 구현은 진행하지 않는다.

## 검증 기록
미실행.
