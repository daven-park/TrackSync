---
id: "058"
title: 봉인된 새 방송의 잠금 정책 파일럿 평가
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["051", "057"]
---

사용자가057의새12개검수를완료했다. 원래packet/봉인/append-only기록을읽기확인했으며
known5/outside3/talk4다. 057의참조·모델·cosine정책을고정한채평가한다.

- R1(FR-15): 단일검수자·12창·직접청취/예측미열람·원문봉인/기록일치를검증하고새root에입력을동결한다.
- R2(FR-15): GTX1080/동일checkpoint·float32/seed33/batch1/동일405ID·810참조로새query12개만추론한다.
  잠금은추론전에끝내고임시오디오를삭제한다. 모델학습·참조교체·창재선정은없다.
- R3(FR-15,NFR-10): cosine≥0.6007872819900513의고정수락/정밀도·정답채움·순위/방송별·라벨별실패를평가한다.
  원문목록밖선언은그대로outside로세고,미확정은제외/별도집계한다. test재보정/새정답생성은없다.
- R4(NFR-01,NFR-10): raw순위는보조진단만하고고정정책결과와구분한다. 051통계/독립성게이트·소규모/단서표집한계를보존한다.
- R5(NFR-10): 새실행·봉인정답Dataset·Trace/Issue·입력/코드SHA·E/F/SQLite/bundle을남기고이전기록을보존한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 057봉인을검증하면원문/append기록과일치하는12개·원래잠긴정책/참조만새root에동결하고미봉인/변조를거절한다 | R1 | 합성/실자료 I/O |
| AC-2 | 고정점수의합성자료에서outside/미확정/오답/무수락을숨기지않고고정정책/그룹지표·051게이트를재현한다 | R3,R4 | 합성 I/O·기존unit확인 |
| AC-3 | 잠금뒤에12query만GTX1080에서추론하고길이/shape/SHA·cleanup·재개불변을검증해고정정책을적용한다 | R2,R3 | 실제GPU/음원 I/O |
| AC-4 | 새정답Dataset/run/Trace·Issue와소비표시를별도로남기고부모불변/재게시0·F SHA/SQLite/bundle을확인한다 | R5 | native/실자료 I/O |

미결 사항: 없음.
057의metadata host분리/단서표집·2source군집은운영확률표본이나음성독립성확정이아니다.
confidence gate의probability_sampled/independence_attested를true로바꾸거나12창으로95%서비스승인을하지않는다.
UI/API/DB스키마·020/021·모델/카탈로그/threshold변경은범위밖이다.

## 검증 기록
2026-11-24. 정의/계획/구현 a38ab17..7afae05. 최종 문서 커밋은 에이전트 보고서에 추가한다.
ruff check/format check/mypy76 통과. unit816 passed, integration170 passed.
전체986 passed/8 deselected,3329Stmts/0Miss/682Branch/0BrPart/100%.
e2e7 passed/1 skipped(기본 위치의 PANNs 체크포인트 없음)/986 deselected.
e2e 전8000/3000/8099 free·실제DB source행0. 격리 테스트/실제 판정 쓰기·자동 봉인 없음.
계약·엄격 타입/도메인 의존 일치. UI/API/DB스키마·프론트 소스 변경 없음, 화면 검증 대상 없음.
실제 GTX1080 query12/고정405·810/19.993초·float32/cleanup/재개 추론0·점수 재사용/변조 거절.
고정 정책: 정답 채움1/5(20%), 수락1/1, outside0/3, 토크0/4, cosine top1=3/5/top5=4/5.
임계값 피팅/정답 변경/새 참조 추론/모델 학습0. 단서 표집·독립성 미확정·표본1로 051 게이트 불통과.
새 run 05f17e46b33c4ff9bd91a5d3e34db99b, 정답 Dataset12/Trace12+요약1/Issue1.
기존9run/6Dataset/5Issue·원본870/보호199 SHA 불변, 재게시 추가run/Dataset0.
F 424SHA·온라인SQLite integrity ok/32전체runs.
최종 코드 bundle/문서 E-F 검증은 close.py. 직접 청취·전체구간 탐지·운영95%는 검증하지 않았다.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 058-prepare-control.py / 실제 prepare / 봉인 확인 | 원문12/append·seal·packet 일치, 미봉인/입력 변조 거절, 재사용, 원본137 불변 |
| AC-2 | 058-evaluation-control.py / 기존 threshold·precision unit | 오답 known/outside/미확정 수락·무수락·빈 분모·방송별/통계 차단 합성 검증 |
| AC-3 | extraction-check.py / run 재개 / evaluation-replay.py | 실제 GTX1080 query12/405·810 고정, 19.993초/float32(1,1024), cleanup, 재개0, 결과 재사용/복사본 변조 거절 |
| AC-4 | publication-check.py / backup.py / close.py | 새 정답Dataset12/Trace12+요약/Issue, 부모9run·6Dataset·5Issue·원본870/보호199 불변, 재게시0/F SHA·SQLite/bundle |
