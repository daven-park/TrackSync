---
id: "057"
title: 고정 참조 조건의 새 performer 방송 검수 준비
status: Done
milestone: M4
domains: [REC, UI]
prd: [FR-15, FR-16, NFR-04, NFR-10]
depends_on: ["051", "053", "056"]
---

056에서기존cosine채움은4/8→5/8,재보정은6/8이나같은performer/개발자료의탐색결과다.
사용자의새공개chapter방송선정·직접검수·필요할때만요청하며계속진행하라는기존지시로다음검수준비를진행한다.
기술결정: 사용자가선택한채움확대/정밀도95%목표와054의사전선택규칙에따라056 cosine frontier의
선택값0.6007872819900513과6곡Music참조조건을검증후보로고정한다. 서비스채택/목표달성결정은아니다.

- R1(FR-15,NFR-10): 이전영상/performer를제외한2새performer의공개chapter방송을metadata로발견한다.
  공개단서3창+균일대조3창을각방송에서score-free로선정하며정답은모두검수전이다.
  네이티브chapter가없는경우공개댓글의명시적timestamp/완전제목단서를원문과함께보존한다.
- R2(FR-15): 056의405곡/810참조와동일checkpoint·cosine0.6007872819900513을새정답/점수전에잠근다.
  12×20초의별도잠금파일럿이며표본/군집/독립성한계를남긴다. 12창으로운영정밀도95%를보증하지않는다.
- R3(FR-16): 기존인라인검수/별칭검색/직접청취확인·저장·봉인을새packet에연결한다.
  모델점수·공개곡목정답을미리보여주거나실제판정을자동작성하지않는다.
- R4(NFR-04,NFR-10): metadata원문·선정/제외/seed·코드/참조SHA·MLflow미검수Dataset·E/F복원계보를남긴다.
- R5(FR-16): 실제영상/화면/합성저장·모바일/테마·원본불변을확인한뒤에만사용자에게12개직접청취·봉인을요청한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | source후보를주면이전영상/performer와중복performer/channel을제외한결정적2source만선택하고부족/중복ID를거절한다 | R1 | unit |
| AC-1b | 공개timestamp행은유효하고증가하는시각/60~900초span의완전제목·유일ID만단서로삼고애매/잘못된시각을거절한다 | R1 | unit |
| AC-2 | 실제/합성새packet은12×20초·두performer·단서/대조비중복·405ID·모두test/미검수와고정조건을보존한다 | R1,R2,R4 | 합성/실자료 I/O |
| AC-3 | 기존화면/별칭검색·동영상·양테마/375px·콘솔·합성저장이동작하고실제0/12·봉인0을유지한다 | R3,R5 | HTTP/브라우저 |
| AC-4 | 새미검수Dataset/준비run의expectation은비어있고부모불변·재게시0/F SHA·SQLite/bundle을확인한다 | R4 | native/실자료 I/O |

미결 사항: 없음.
이작업은검수준비까지다. 실제사용자판정·봉인전에query임베딩/인식점수/평가를실행하지않는다.
metadata에서확인한performer명은음성/소유권의청취확정이아니므로독립성attestation은false로유지한다.
카탈로그단서로표집한작은파일럿은운영확률표본이아니다. 051게이트/020·021보류를풀지않는다.

## 검증 기록
2026-11-24. 정의/계획/구현 dd5009d..6e34370,최종검증문서커밋은보고서에추가한다.
ruffcheck/formatcheck/mypy76통과. unit816 passed, integration170 passed,
전체986 passed/8 deselected,3329Stmts/0Miss/682Branch/0BrPart/100%.
e2e7 passed/1 skipped(실오디오선택실행)/986 deselected. Node DOM4 passed.
e2e전8000/3000/8099free·실제DBsource행0. 격리테스트/실제정답쓰기·자동봉인없음.
계약·엄격타입/도메인의존일치,제품API/DB스키마/프론트소스변경없음.
Orca 실제8772/375px양테마·iframe2/무음2초transport각2·console0·overflowfalse,실제0/12·합성저장1.
음성직접청취/가창내용정답은확인못했고사용자가담당한다. 원래052의12개재검수는필요없다.
고정056참조/405ID·810행·cosine0.6007872819900513/동일checkpoint를새labels/query전에봉인했다.
metadata상새host2/12×20초·role test의작은잠금파일럿이며probability_sampled/independence_attested/service_approved는false다.
Dataset12/빈expectations0·준비Trace12·새추론0/이전8run·5Dataset·5Issue·원본733/보호199불변·재게시0.
F279SHA·온라인SQLiteok31run·이전모델/원본복원계보유지. 최종bundle/코드·보고E/F확인은close.py.
검수준비스펙만Done이며직접청취·봉인전추론/평가는HANDOFF에따라멈춘다.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | test_fresh_sources_exclude_consumed_performers_and_channels / test_fresh_sources_reject_insufficient_or_duplicate_candidates | unit7/이전영상·performer·중복channel분리/결정적순서/부족·중복ID거절 |
| AC-1b | test_public_timeline_requires_unique_complete_title / test_public_timeline_rejects_invalid_timestamps | unit9/명시시간·유일완전제목·버전/부분문자/잘못된시간·순서/범위거절 |
| AC-2 | 057-prepare-control.py / 실제 prepare | 합성/실제2source·12×20초·6단서/6균일·비중복/405ID·810참조/고정정책·실제정답/추론0·재사용/변조 |
| AC-3 | 057-ui-check.json / http-control.py / Node DOM | 실제iframe2/무음2초transport2/375px양테마·overflow/console0·합성HTTP저장1/봉인422·실제0/12/DOM4·alias55 |
| AC-4 | publication-check.py / backup.py / close.py | Dataset12/빈expectations0·Trace12/이전8run·5Dataset·5Issue·원본733/보호199불변/재게시0/F279SHA·SQLiteok31run |
