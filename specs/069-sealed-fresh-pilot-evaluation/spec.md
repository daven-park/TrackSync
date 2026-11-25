---
id: "069"
title: 봉인된 새 8구간의 고정 조건 평가와 브랜치 결론
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["068"]
---

068의8구간이 점수 계산 전에 사람이 봉인됐다. 알려진 정답2·목록밖4·말소리2의 원문을 보존하고
408곡816행/모델/θ를 그대로 평가한다. 이번 연구 브랜치의 끝과 후속 제품 작업을 명확히 구분한다.

- R1(FR-15,NFR-10): 실제봉인 dbf6d145e35e1475e0a0569f4e6027b953781ea5e6a6d0fea161013dae7f6116,
  packet d98be1658a50e0059eb97a9a9c3a7e00359f4c6b007ad6aa10afbb08b2b0d54f를 검증/스냅샷한다.
  raw label과 frozen provider-ID 파생 membership을 추론 전에 분리 고정한다.
- R2(FR-15,NFR-01): GTX1080 float32/seed33/batch1·20초8query를 최대480초/명령·소규모 재개로 추론한다.
  기존 참조/θ/표본 변경0·모델학습0·실패terminal·원본audio정리·환경/latency/SHA를 기록한다.
- R3(FR-15,NFR-10): 원문/승인ID 해석의 precision/known fill/rank·목록밖/비가창 오채움·실패/미확정/출처별 결과를 나눈다.
  빈 분모는null, 실패를 조용히 분모에서 지우지 않는다. 수치 재현과 서비스 게이트/한계를 기록한다.
- R4(NFR-10): pending068 Dataset은 보존하고 새 봉인 gold Dataset·Trace/Issue·원본/부모 불변·E/F/SQLite/bundle을 남긴다.
- R5(FR-15,NFR-10): 이전 실험을 출처별로 요약하고 100% 주장과 사후 개발/새 파일럿을 구분한 브랜치 결론을 쓴다.
  끝은 평가/감사/재현/적용판단이다. 서비스95%의 근거가 부족하면020·021을 보류하며 자동으로 추가 검수/학습을 시작하지 않는다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 실제봉인을 주면8원문/청취·비노출 선언/점수미계산·고정조건·ID해석/계보를 잠그고 변조를 거절한다 | R1 | 격리 I/O·실제봉인 E2E |
| AC-2 | 추론하면8terminal 결과·벡터/점수/SHA·재개/변조거절·audio0·고정408/816을 확인한다 | R2 | 격리 I/O·GTX1080 E2E |
| AC-3 | 결과를 주면precision/채움/rank/음성유형/실패를 분리하고 원문·θ불변·수치재현/서비스게이트를 확인한다 | R3 | 격리 I/O·실측 E2E |
| AC-4 | 게시/복원하면gold8원문·기존pending빈기대값·부모20run10Dataset16Issue/보호199 불변·재게시0/backup을 확인한다 | R4 | native E2E |
| AC-5 | 결과와 이전보고를 주면연구완료범위/서비스적용근거/보류/다음제품결정을출처와함께기록하고ML보류를자동구현하지않는다 | R5 | 문서·교차검증 |

미결 사항: 없음. 실제 봉인 확인 완료. 제품 적용/학습 결정은 범위 밖이다.
범위 밖: 정답 수정·참조 보강·θ재보정·새 표본 추가·독립95% 인증·서비스 통합·모델학습·020/021 구현.

## 검증 기록
2026-11-25(KST). 정의/계획/구현 053b515..357fe84; 최종문서commit은에이전트보고서/close receipt.
ruff/format check/mypy76, unit816 passed/integration170 passed.
전체986 passed/8 deselected,3329Stmts/0Miss/682Branch/0BrPart/100%.
e2e7 passed/1 skipped(기본PANNs checkpoint없음)/986 deselected.
실제DBsource0·8000/3000/8099free 확인 후 격리e2e.
UI/API/제품DB/프론트변경없음·새화면검증대상없음. scripts제어I/O는pytest986개coverage와별도다.
봉인8건의 점수전청취/비노출/SHA확인·GTX1080 query8성공0실패. 고정408/816·θ로known2/2정답채움/수락2/2,전체가창2/6,밖4/말소리2모두거절. p=.9025와표집/독립성한계로95%게이트미통과·서비스미승인. 새참조0/학습0/θ수정0. 연구종료범위와후속020·021보류를BRANCH-CLOSEOUT.md에기록.

| AC | 실제 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 069-prepare-control.py / seal-check.json | 8청취·점수전봉인/원문·ID계획동결·재사용/입력변조·선행점수seal거절 |
| AC-2 | 069-inference-control.py / GPU1·2·reuse | 8success·0fail·raw/norm/408순위재현·terminalfail재시도방지·변조거절·model_loadedfalse재사용/audio0 |
| AC-3 | 069-evaluation-control.py / evaluation.json | 실패분모/오채움/빈분모null합성controls·원문8불변·known2/2/전체2/6·8재현·gatefalse |
| AC-4 | publication-check / backup / close | 새gold8·pending빈기대값유지·Trace8+요약/Issue·부모20/10/16·2916/199불변·재게시0·F208SHA/SQLite43run/bundle |
| AC-5 | 069-closeout-control.py | 과거분모·현재실측·DESIGN/도메인/README/종료범위일치·020/021보류·자동추가검수없음 |

