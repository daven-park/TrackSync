---
id: "045"
title: 봉인 판정 대조와 공식 raw 거리 블라인드 파일럿
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, FR-16, NFR-04, NFR-10]
depends_on: ["043", "044"]
---

# 045 봉인 판정 대조와 공식 raw 거리 블라인드 파일럿

044의12창이 모두 직접청취/예측미열람 선언으로 봉인됐다. 보정용6창만 확인했으며 test는 아직 열지 않았다.
보정용은 사용자선택 out_of_catalog5창/uncertain1창이지만 그중Shawn Mendes의 곡은405목록에같은제목/가수로있다.
사용자가목록에서못찾은것과음악작품이카탈로그에없는것을구분하고 원래판정은고치지않는다.

- R1(FR-16,NFR-10): 보정용/향후test의 직접 곡명·가수와동결405곡의엄격한정규형을대조해파생매핑을남긴다.
  유일한제목+가수일치만known으로연결하고다중후보/미상은제외한다. live/version/feat 단어를지우거나새alias를상상하지않는다.
- R2(FR-15,NFR-10): 공식 CLEWS raw 제곱유클리드/차원수를주조건으로,같은새raw입력의L2cosine을고정비교조건으로계산한다.
  기존정규화캐시를raw로복원하거나raw에cosine threshold를재사용하지않는다.
- R3(NFR-04): 고정405곡/providerID를유지해새reference를만들고12창을소량씩재개가능하게추출한다.
  raw/norm·source/decoded SHA·checkpoint/코드/요청조건·실패·시간을보존하고오디오는매항목즉시삭제한다.
- R4(NFR-10): 보정용만으로사전명시한gap기준의pilot threshold를고정한뒤test를1회평가한다.
  양성/음성없음·known1위오류·거리겹침은reject_all로고정하며test보고바꾸지않는다. 이것은운영승인기준이아니다.
- R5(NFR-10): 봉인 원본/파생매핑/전체실패·순위·UNKNOWN/미확정분모·소표본/동일곡중복·MLflow계보와백업을보존한다.
  test를열기전lock을검증하며준비Dataset은수정하지않는다. 결과부족/실패도공개한다.

|AC|Given/When/Then|R|티어|
|---|---|---|---|
|AC-1|declared known/명시적outside의유일일치·중복·불일치·미확정·talk/BGM을정확히분류하고원본을고치지않는다|R1|unit/실자료|
|AC-2|raw거리의스케일·다중창/song min·tie·잘못된shape/ID/비유한입력에서공식수식과일치하거나거절한다|R2|unit/공식코드대조|
|AC-3|positive/negative gap midpoint·분모없음·known오류·overlap·잘못된값에서pilot rule을고정한다|R4|unit|
|AC-4|봉인/packet/split/코드·405providerID를동결하고test는hash복사만하며변경을거절한다|R1,R3,R5|합성/실자료|
|AC-5|GTX1080에서새raw/norm추출·405ID완전성·source/decoded SHA·temporary삭제·재개/실패를검증한다|R2,R3|실제GPU/합성I/O|
|AC-6|동일raw에서두거리비교·calibration only lock·test1회·재실행재사용·부족분모를기록한다|R2,R4|합성/실제파일럿|
|AC-7|새MLflow run·선언기반Dataset·recorded_output Trace·원본/준비run보존·E/F백업·해석한계를명시한다|R5|실자료/문서|

미결 사항: 없음.
모델훈련·정답이후카탈로그추가·실제SEG전체경계/재현율·서비스승인·020/021은범위밖이다.
서비스승인용표본수/품질기준은이번작은pilot로대신정하지않는다.

## 검증 기록
2026-11-23, 구현 범위 `13d0dfc694df3d9edf36103cb476670834a61db2..e7cf390`.
고정 순서 ruff→format→mypy(65 source files)→unit(597 passed)→integration(170 passed)→
전체(767 passed, 6 deselected; 2786 Stmts/0 Miss/540 Branch/0 BrPart/100%)→
e2e(5 passed, 1 skipped, 767 deselected) 통과.
PANNs e2e는 기본 checkpoint 경로 부재로 skip됐고 해당 종단 확인은 미완료다.

| AC | 실행 근거 | 결과 |
|---|---|---|
| AC-1 | test_resolve_identity/test_declared_known_id_must_exist, 실제 봉인 매핑 | 원본 불변·엄격 유일일치·미확정/음성 분류 통과 |
| AC-2 | test_raw_geometry/test_invalid_raw_inputs, 공식 nsqeuc 실벡터 대조 | 11개 unit, 최대오차5.355039e-7 |
| AC-3 | test_calibration_rule/test_invalid_calibration_values | 11개 rule case, 실제 overlap→reject_all |
| AC-4 | 045-freeze-check.py/045-T4-check.log | 405ID·test미파싱·원본보존·변조거절·봉인F백업 |
| AC-5 | 실제 GTX1080 추출/045-final-evidence.py | 405곡/810ref창/query12창·실패0·raw/norm·audio0 |
| AC-6 | 045-lock-check.py/실제 test receipt/재실행 | 합성 prelock/변조거절, 실제1회·재사용/미채점 |
| AC-7 | 045-mlflow-check.py/045-T7-reuse.log/백업 | 새run/Dataset각6/13Trace/Issue·준비Dataset불변·F2864파일SHA |

계약 대조: 도메인/API 의존·Any/맨 컬렉션/type-ignore 추가 없음, strict mypy 통과.
서비스 API·DB/ERD·UI 변경 없음; 프론트/화면 검증은 대상 아님.
보정 known1/outside4/unresolved1, test known0/outside2/non_singing3/unresolved1.
독립 known 식별정확도는 분모0으로 미정의. 서비스 승인을 보류한 파일럿 실패도 정상 보존했다.
원문 커버리지·태스크별RED/GREEN·결정·백업은 `.agent-reports/045.md`,
결과는 [REPORT.md](REPORT.md), 후속 멈출 지점은 [HANDOFF.md](HANDOFF.md).

