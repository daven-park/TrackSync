---
id: "053"
title: 동결 제공자 표기로 검수 검색 누락 방지
status: Done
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
2026-11-24. 정의/계획/구현 범위20891e7..4c55bdd, 검증 문서커밋은이후추가.
ruffcheck/formatcheck/mypy70통과. unit730 passed, integration170 passed,
전체900 passed/8 deselected,3094Stmts/0Miss/616Branch/0BrPart/100%.
e2e7 passed/1 skipped(실오디오 선택실행)/900 deselected. Node4passed.
e2e전8000/3000/8099비어있음·실제DB source행0. 격리테스트만실행했다.
원래JSON/API필드/보안/명시선택/ReviewPacket/schema44/DB계약유지.
UI변경없음,Orca 합성검색화면375px양theme/console0/가로넘침없음/결과1개여도선택빈값.
실제8770은0/12·attestationfalse·iframe준비;실제판정/봉인없음.
새라벨/모델추론/성능평가/MLflow run·Dataset0. 음성내용·정답은확인못함(사람청취필요).
검색metadata의도구변경으로기존052의당시publisher/server코드artifact를덮어쓰지않았다.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | test_aliases_preserve_canonical_identity / test_aliases_reject_foreign_identity 및 기존검색22 | unit36 passed, canonical/중복방지/혼합언어/외부ID거절 |
| AC-2 | 053-alias-control.py / 실제prepare+재사용 | 합성17검사, 실제405곡/55별칭/350동일·packet불변 |
| AC-3 | test_blind_search_uses_verified_metadata_aliases / 기존HTTP2 / 053-http-check.py | e2e3 passed, 실제55/55·ID유지·중복0·private404/Host403·실제0 |
| AC-4 | NodeDOM4 / Orca synthetic375px·양theme·console / preservation·backup·close | 자동선택없음/실제판정0·052원본56/보호199/부모5run·4Dataset·2Issue 불변/E·F |
