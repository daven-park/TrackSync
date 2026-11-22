---
id: "042"
title: 판정 기반 카탈로그 진단과 확장 인덱스 개발 비교
status: Done
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-10]
depends_on: ["037", "041"]
---

# 042 판정 기반 카탈로그 진단과 확장 인덱스 개발 비교

사용자가 예외8개를1confirm/5correct/2unsure로판정하고다음카탈로그대조·오류분석진행과할일정리를요청했다.
음원ID밖이라는것만으로동일곡이없다고단정할수없고,짧은검수창과긴후보집계를구분해야한다.
기존033/CLEWS결정·037실행조건을유지한실험만하며020/021/서비스연결은착수하지않는다.

- R1(FR-16,NFR-10): 검수snapshot과고정400곡을ID·정규형제목/가수로대조하고같은곡가능성/메타데이터불일치를확정누락과구분한다.
- R2(NFR-10): 최신판정·미확정제외·검수창범위로수치를집계하고단일점수수락과기존가드의차이를보인다. 미검수auto/보류는정답으로만들지않는다.
- R3(FR-16,NFR-04): 식별된추가곡은실제provider metadata/preview가있을때별도실험reference를만들고기존모델/20초10초/L2cosine으로원래query를재검색한다.
  원래400곡/reference/83후보/사용자action은유지하고preview원본은즉시삭제한다. 실패/순위악화도보존한다.
- R4(NFR-10): 검수창primary/전체후보secondary비교와83개전체상태변화를MLflow에development로보존하며정답노출후405곡이독립성능임을주장하지않는다.
- R5(FR-16): 사용자의필수/선택작업·진행가능범위·독립평가/서비스연결조건을구체적으로기록한다.

|AC|Given/When/Then|R|티어|
|---|---|---|---|
|AC-1|ID동일/다른발매본가능/제목만·가수만일치/메타데이터미발견을구분|R1|unit/실자료|
|AC-2|최신판정·미확정제외·분모0·미검수비정답·점수가드반사실을정확히집계|R2|unit/실자료|
|AC-3|동결입력/providermetadata와별도reference를보존하고원래83순위재현·400prefix·원본SHA·음원삭제를검증|R3|합성실행/실제GPU실행|
|AC-4|예측/원래점수/교정기록을덮지않고검수창/전체구간·미검수상태변화·실패를모두기록|R3,R4|실험/MLflow|
|AC-5|후속프로토콜과사용자필수/선택할일·독립평가게이트를명시|R5|문서/실행|

미결 사항: 없음. 모델재학습/threshold튜닝·Music오디오취득·실서비스변경은범위밖이다.
공개iTunespreview만잠시처리한다. 해당곡preview없음/metadata불일치는blocked_reference로남기고정답에맞춰다른음원을고르지않는다.

## 검증 기록
## 최종 검증 기록 (2026-11-22)

커밋 범위 `6eb3ef0c4979b085fc7ccb6b5317605827c73742..dd4aa7d49f5d4071369ef7db9fd0674afdcd6fe7`. 고정7단계 ruff→format→mypy→unit→integration→coverage→e2e 통과.
All checks passed;313 files already formatted;Success: no issues found in62 source files.
앱frontend/API/DB/lock/UI 변경 없음. 화면 테스트는 적용 대상이 아니며 보고서는 실측 JSON과 대조했다.
e2e1skip은 기본경로 PANNs 체크포인트 미설치이며042에서PANNs를다시실행한것으로표시하지않는다.

```text
============== 545 passed, 175 deselected, 8 warnings in 18.70s ===============
============== 170 passed, 550 deselected, 2 warnings in 13.33s ===============
715 passed, 5 deselected, 8 warnings in 47.19s
========== 4 passed, 1 skipped, 715 deselected, 2 warnings in 14.42s ==========

Name                                                  Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------------------------
src\setlister\__init__.py                                 0      0      0      0   100%
src\setlister\api\__init__.py                             0      0      0      0   100%
src\setlister\api\auth.py                                52      0      8      0   100%
src\setlister\api\e2e_session.py                         32      0      6      0   100%
src\setlister\api\main.py                                29      0      0      0   100%
src\setlister\api\ownership.py                           16      0      2      0   100%
src\setlister\api\routers\__init__.py                     0      0      0      0   100%
src\setlister\api\routers\auth.py                        55      0      4      0   100%
src\setlister\api\routers\jobs.py                        95      0     16      0   100%
src\setlister\api\routers\songs.py                       17      0      2      0   100%
src\setlister\api\routers\timeline.py                    13      0      0      0   100%
src\setlister\api\routers\tracks.py                      34      0      2      0   100%
src\setlister\api\schemas.py                             80      0      0      0   100%
src\setlister\api\seed.py                                17      0      2      0   100%
src\setlister\catalog\__init__.py                         0      0      0      0   100%
src\setlister\catalog\answers.py                         75      0     14      0   100%
src\setlister\catalog\build.py                          170      0     56      0   100%
src\setlister\catalog\itunes.py                          98      0     12      0   100%
src\setlister\catalog\models.py                          36      0      0      0   100%
src\setlister\catalog\seed_catalog.py                    25      0      6      0   100%
src\setlister\db\__init__.py                              0      0      0      0   100%
src\setlister\db\database.py                             22      0      4      0   100%
src\setlister\db\models.py                              109      0      0      0   100%
src\setlister\features\__init__.py                        0      0      0      0   100%
src\setlister\features\base.py                            8      0      0      0   100%
src\setlister\features\chroma.py                         18      0      2      0   100%
src\setlister\features\datacos_loader.py                 17      0      6      0   100%
src\setlister\features\synthetic.py                      26      0      2      0   100%
src\setlister\index\__init__.py                           0      0      0      0   100%
src\setlister\index\vector_store.py                      59      0     18      0   100%
src\setlister\ingest\__init__.py                          0      0      0      0   100%
src\setlister\ingest\ffmpeg.py                           31      0      6      0   100%
src\setlister\ingest\orchestrator.py                     33      0      6      0   100%
src\setlister\ingest\pipeline.py                         84      0      8      0   100%
src\setlister\ingest\resume.py                           40      0     10      0   100%
src\setlister\ingest\retry.py                            13      0      4      0   100%
src\setlister\ingest\size_check.py                       31      0      8      0   100%
src\setlister\ingest\youtube.py                          19      0      6      0   100%
src\setlister\pipeline\__init__.py                        0      0      0      0   100%
src\setlister\pipeline\assisted_review.py               101      0     42      0   100%
src\setlister\pipeline\build_catalog_index.py            83      0     16      0   100%
src\setlister\pipeline\build_reference_db.py             28      0      2      0   100%
src\setlister\pipeline\compare_audio.py                  18      0      0      0   100%
src\setlister\pipeline\evaluate.py                       42      0     12      0   100%
src\setlister\pipeline\experiment_tracking.py           102      0     20      0   100%
src\setlister\pipeline\label_review.py                   90      0     38      0   100%
src\setlister\pipeline\recognition_eval.py               87      0     20      0   100%
src\setlister\pipeline\recognition_observability.py      28      0      0      0   100%
src\setlister\pipeline\review_catalog.py                 67      0     14      0   100%
src\setlister\pipeline\review_diagnostics.py             79      0     20      0   100%
src\setlister\pipeline\review_youtube.py                 92      0     12      0   100%
src\setlister\pipeline\segment_eval.py                  127      0     20      0   100%
src\setlister\segmentation\__init__.py                    0      0      0      0   100%
src\setlister\segmentation\audioset.py                   50      0     14      0   100%
src\setlister\segmentation\frames.py                     17      0      6      0   100%
src\setlister\segmentation\heuristic.py                  34      0      2      0   100%
src\setlister\segmentation\panns.py                      60      0      8      0   100%
src\setlister\segmentation\spans.py                      40      0      8      0   100%
src\setlister\segmentation\store.py                      21      0      0      0   100%
src\setlister\tracklist\__init__.py                       0      0      0      0   100%
src\setlister\tracklist\schemas.py                       50      0      4      0   100%
src\setlister\tracklist\service.py                       70      0     26      0   100%
-------------------------------------------------------------------------------------------------
TOTAL                                                  2640      0    494      0   100%
```

|AC|실행한 검증|결과|
|---|---|---|
|AC-1|test_catalog_evidence/ambiguity · 실제5교정+1확인 대조|통과|
|AC-2|test_reviewed_summary/exclusions · 최신/unknown/duplicate/분모0 ·8판정·83전체|통과|
|AC-3|042-prepare-check 4합성시나리오·프로토콜변경거절 ·두모델원래83top5각재현·prefix·SHA·음원삭제|통과|
|AC-4|두모델preview/full 전83개 결과·실패경로보존·MLflow新run/83recorded_output/6assisted dataset·idempotency|통과|
|AC-5|USER_ACTIONS 필수/선택2개시각링크·독립라벨/프로토콜게이트·서비스미승격|통과|


|태스크|RED / GREEN|해시|
|---|---|---|
|T1|ModuleNotFoundError RED /7passed GREEN|9d8c3ae|
|T2|missing reviewed_summary 2failed RED /9passed GREEN|1c1dc06|
|T3|RED N/A I/O /unique·duplicate·wrongID·offline·tamper +174원본 GREEN|e0bafce|
|T4|RED N/A GPU I/O /166 top5재현·동일오디오·405prefix·전83조건 GREEN|2ba23fb|
|T5|RED N/A I/O /새run·83trace·6dataset·재게시동일run GREEN|b2ecf88|
|T6|RED N/A 문서 /실측·사용자선택2개·보존/백업 GREEN|dd4aa7d|


계약 검토: metadata 증거와 확정누락 구별, preview primary/full secondary, 최신판정·미확정제외·unknown 비정답,
고정threshold/2모델·prefix/SHA·raw삭제·development역할과일치한다. 새 src Any/맨컬렉션/typeignore/API의존/불필요추상화없음.
실제곡/경계청취·새독립성능·공식raw거리·전체서비스latency·운영405승격·020/021은확인/실행하지않았다.
