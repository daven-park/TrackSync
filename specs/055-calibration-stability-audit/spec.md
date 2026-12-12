---
id: "055"
title: 저장 보정점수의 방송 분리 안정성과 신뢰도 한계 진단
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["051", "054"]
---

054에서 단일 threshold를 다시 골라도 채움은4/8로 기존cosine과 같았다. 추가청취 없이
고정된12개 점수로 방송단위 분리 진단과 단순신뢰도 특징의 한계를 확인한다.

- R1(FR-15): 한방송을 통째로 제외한 다른방송들로 보정한 정책을 제외방송에 고정적용한다.
  학습/평가 source·case ID를 남기고 완전히같은12개 보정자료를 재사용한 진단으로 표시한다.
- R2(FR-15): 잘못된수락의 raw거리/코사인/코사인1·2위차이가 정답top1보다 모두 유리한 경우를 찾는다.
  해당특징이좋을수록수락하는규칙의 조건부 한계이며 모든 인식기/정체의 불가능성이라고 확대하지않는다.
- R3(NFR-10): strict/metadata 연결을 그대로 두고 preview길이/전체길이·offset미확인을 보존한다.
  동일곡·다른구간의차이로부터 원인을확정하거나 라벨·참조를고치지않는다.
- R4(NFR-01,NFR-10): 새추론/정답/참조/Dataset없이 별도결과·MLflow진단run·E/F복원계보를 남긴다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 합성방송별로분리하면 제외source/case가피팅입력과겹치지않고 고정threshold지표·빈자료/검증·항상독립false를유지 | R1 | unit |
| AC-2 | 합성신뢰도에서오답이세특징모두유리한경우만유일case로근거를남기고 미확정/동점·외부·중복검증을보존 | R2 | unit |
| AC-3 | 054결과SHA를검증해방송별분리/지배관계/참조길이근거를재현하고 입력·출력변조거절·재사용불변 | R1,R2,R3 | 합성/실자료 I/O |
| AC-4 | 054Dataset을읽기참조하는새진단run만만들고 부모·모델/라벨·벡터불변/중복0·F/SHA/bundle을확인 | R4 | native/실자료 I/O |

미결 사항: 없음.
같은performer·선정된3방송12창을재사용한다. 그룹분리를했다고독립운영test나95%입증이라고하지않는다.
새모델/참조확대/가창정답변경/020·021 구현은범위밖이며필요시구체적인새조건을별도로정한다.

## 검증 기록
2026-11-24. 정의/계획/구현1326e99..6d18c9c, 최종검증문서커밋은보고서에추가한다.
ruffcheck/formatcheck/mypy73통과. unit785 passed, integration170 passed,
전체955 passed/8 deselected,3230Stmts/0Miss/636Branch/0BrPart/100%.
e2e7 passed/1 skipped(실오디오선택실행)/955 deselected. e2e전8000/3000/8099free·실제DBsource행0.
새UI/API/DB변경없어브라우저/프론트검증대상아님. 엄격타입·도메인의존·계약일치.
고정12개/라벨/모델/참조·054결과를재사용하는진단이며새독립성능으로표시하지않았다.
OOF두거리3/8·수락3/3,세특징단조조건부무오류채움상한4/8. preview29.976초/offset·원인미확인.
새GPU/오디오/라벨/Dataset0, Trace6+1·Issue,부모6run/5Dataset/3Issue·dataset4DB테이블원문불변.
F63SHA·온라인SQLiteok29run·source/모델복원계보유지,최종bundle/source/보고E·F검증은close.py.
사용자056공식YouTubeMusic6곡참조구간실험선택을제안SHA/답변과함께보존했다. 추가검수없이새SDD로진행한다.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | test_source_holdout_keeps_complete_sources_out / test_source_holdout_handles_empty_or_invalid_evidence | unit9 passed/전체source·case분리/빈분모·오답·입력검증 |
| AC-2 | test_confidence_dominators_require_all_features / test_confidence_dominators_reject_duplicate_cases | 추가unit15 passed/세특징동시·동점·불명제외·ID/유한값검증 |
| AC-3 | 055-audit-control.py / 실제generate+재사용 | 합성최소2후보/참조join·offset불명·변조거절,실제OOF3/8·지배2·조건부상한4/8·참조6곡교차검증 |
| AC-4 | publication-check.py / backup.py / close.py | 새Dataset·추론0/부모6run·5Dataset·3Issue/DBdataset4테이블불변/보호199·054source80·052source63/F63SHA·SQLiteok29run |
