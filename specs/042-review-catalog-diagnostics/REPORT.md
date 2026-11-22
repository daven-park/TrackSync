# 042 판정 기반 카탈로그 진단과 확장 인덱스 개발 비교

2026-11-22. 사용자 판정 8개를 동결하고 기존 카탈로그 대조, 추가 5곡의 임베딩과 별도 405곡 인덱스 비교까지 실행했다.
기존 서비스 자료·400곡 인덱스·점수·판정은 유지했다. 새 인덱스는 개발 실험이며 운영에 반영하지 않았다.

## 결과 해석

판정은 맞아요1·교정5·미확정2다. 곡명 비교 분모는 확정6개이며 미확정2와 미검수75개를 정답으로 쓰지 않았다.
이 6개는 위험 후보를 보고 판단한 자료이고, 추가 레퍼런스도 그 판정 후 골랐다. 모든 아래 수치는 개선용 진단이며 서비스 정확도가 아니다.

|모델|검색 범위|기존400: 1위 일치|확장405: 1위 일치|확장405: 상위5개 일치|
|---|---|---:|---:|---:|
|clews|원래 검수 재생창 · 주 지표|1/6 (16.7%)|4/6 (66.7%)|5/6 (83.3%)|
|clews|긴 후보 전체 max · 보조|1/6 (16.7%)|6/6 (100.0%)|6/6 (100.0%)|
|cqtnet|원래 검수 재생창 · 주 지표|0/6 (0.0%)|3/6 (50.0%)|4/6 (66.7%)|
|cqtnet|긴 후보 전체 max · 보조|0/6 (0.0%)|5/6 (83.3%)|5/6 (83.3%)|


CLEWS 긴 구간의6/6만 택하면100%처럼 보인다. 실제 사람이 확인한 재생창은4/6이므로 그 수치를 주 지표로 기록한다.
확장한 뒤에도 관객이 될게는 재생창에서6위, 여우비는2위였다. 같은 후보의 다른 창에서는1위다.
토크/도입·가창 비율, 프리뷰와 연주의 부분 차이, 긴 구간 집계가 원인 후보이며 직접 청취나 경계 검증 없이 하나로 확정하지 않는다.
400→405 비교는 모델 학습 개선이 아니라 검색 대상 추가의 효과다. L2 cosine·20초/10초·float32·seed33·체크포인트를 유지했다.
공식 raw CLEWS 거리 재평가나 새 독립 test 결과는 아니다.

## 카탈로그 대조

|교정 곡|고정400곡 대조|확장 레퍼런스|
|---|---|---|
|I stan U / IU|가수 일부 일치, 같은 제목 없음|iTunes 1731352618 · 프리뷰 확인|
|T.B.H / QWER|제목·가수 일치 단서 없음|iTunes 1737366585 · 프리뷰 확인|
|サムライハート(Some Like It Hot!!) / SPYAIR|제목·가수 일치 단서 없음|iTunes 1535609758 · 프리뷰 확인|
|Prince of the sea / Park Myung Soo|제목·가수 일치 단서 없음|iTunes 1546592580 · 프리뷰 확인|
|Fox Rain / Lee Sun Hee|제목·가수 일치 단서 없음|iTunes 1638314938 · 프리뷰 확인|


동일 ID·정규형 제목/가수를 대조했고 같은 제목+가수의 다른 발매본 후보는 없었다. 메타데이터 미발견을 전 세계 동일곡 부재로 단정하지 않는다.
IU의 혼합 크레딧 대신 실제 Music metadata의 단일 author=IU와 title=I stan U를 사용했고, 유일한 제목/가수 일치 iTunes 항목을 연결했다.
다른4곡은 사람이 선택한 provider ID를 그대로 재조회했다. 불일치/다중 후보/프리뷰 없음/조회 실패는 막힘으로 남기는 합성 검증을 통과했다.
Gangnam Style s015는 기존 레퍼런스와 동일 ID였다. 기존 CSV·정답표는 수정하지 않았다.

## 점수만 믿을 때와 기존 가드

기존 단일 threshold 이상 후보는10개: 확인된 정답1·오답5·미확정2·미검수2였다.
기존 모델/구간 일치 가드는 오답5개를 모두 검수로 보냈다. 원래 자동 초안2개는 미검수이므로 자동 정확도는 산출할 수 없다.
확장 인덱스의 자동 초안은4개: 판정 확정1·미확정1·미검수2다. 확정된1개만의1/1을 전체 자동 정확도로 표시하지 않는다.

|상태|기존400|확장405(미승격 실험)|
|---|---:|---:|
|확인 필요|8|8|
|자동 초안|2|4|
|곡명 보류|73|71|

낮은 점수/모델 불일치/창 불일치는 관측 가능한 상태다. 보류71/73개를 카탈로그 밖 곡이나 노래 없음으로 자동 라벨링하지 않았다.
후보 밖의 누락과 PANNs의 실제 BGM/talk 오인식률은 독립 라벨 없이는 확정할 수 없다.

## 실행과 계보

두 모델 모두 원래83개 top5를 ID 및 점수 허용오차1e-6으로 재현했다. 각 추가 프리뷰에서20초 창2개씩 만들었다.
400곡 reference prefix는 array_equal이며 두 모델이 사용한 원본/decoded 오디오 SHA도5곡 모두 같았다.
추가 프리뷰의 다운로드·디코드·임베딩 합계는 CLEWS35.19초, CQTNet9.32초였다. 모델 시작/전체 서비스 처리 지연 측정과 구분한다.
GTX1080·torch2.7.1+cu126에서 실행했고 원본/임시 오디오는 즉시 삭제했다. 방송 query 임베딩을 다시 만들거나 가장 좋은 조건만 고르지 않았다.
E:/TrackSync/experiments/review-042에 입력 snapshot·원본 SHA·provider 원문·프로토콜·참조 벡터·모든83개 결과를 보존했다.
초기 metadata 탐색은 별도 review-042-metadata-probe에 보존하고 최종 프로토콜을 새로 동결한 뒤 비교했다.
초기/검증 후 비교 코드도 각각 SHA에 대응하는 사본을 보존했다. 캐시 재실행에서도 결과가 같았다.

[MLflow 진단 run](http://127.0.0.1:5050/#/experiments/1/runs/4ff96bcc519b47ec85b1bdba950e965d) · Dataset `d-56d9faa126314180bb98c9db39a2a4f3` · recorded_output Trace83개.
Dataset에는 실제 사람의 재생창 판정6개만 있고, 미확정/미검수의 기대 정답은 채우지 않았다.
source_spec042 / assisted_development_diagnostic / eligible_for_independent_test=false / parent037을 기록했다.
Trace 시각은 실제 재검색 시각이나 서비스 latency가 아닌 게시 시각이다. 동일 입력 재게시에서 같은 run을 재사용했다.

## 다음 작업

1. 실제 검수창에서 남은2개 불일치의 가창/토크/도입과 프리뷰 커버리지를 진단한다. 긴 후보 전체의max만으로 구간 전체 곡명을 확정하지 않는다.
2. 카탈로그 밖 곡/토크/BGM을 거절하는 보정 프로토콜을 별도로 고정한다. 점수·margin·모델/창 가드의 역할을 분리한다.
3. 이번 자료는 개발용으로 유지하고 새 영상의 점수 미노출 라벨로 calibration/test를 분리한다. 공식거리 조건도 별도 보정한다.
4. 그 결과 뒤020 연결을 결정한다. 405곡을 서비스에 자동 승격하지 않았다. 사용자의 현재 할 일은 [USER_ACTIONS.md](USER_ACTIONS.md)다.

## 보존과 백업

{"immutable_files": 174, "verified": true, "raw_audio_retained": false, "original_action_prefix_preserved": true, "models": ["clews", "cqtnet"]}

{"backup": "F:\\TrackSync\\experiment-backups\\20261122-171924-042", "sqliteIntegrity": "ok", "runCount": 17, "verifiedFiles": 2049, "rawAudioCopied": false, "browserDraftsCopied": false, "physicalDiskIndependence": "not independently confirmed"}

원본174파일/사용자action prefix를 대조했고, 모델 checkpoint/state SHA와 Sony 소스 clean 상태도 확인했다.
E:의 수치 입력과 별도 support 증거를 F:에 복사하고 SQLite online backup integrity와 파일 SHA를 검증했다.
E:/F: 물리적 독립·다른 호스트 복구·브라우저 localStorage 복제는 확인하지 않았다.
CQTNet의 공식150초 조건이나 모델별 최적 창 비교가 아니라 기존037의20초 조건을 유지한 개발 재현이다.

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
