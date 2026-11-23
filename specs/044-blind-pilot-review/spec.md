---
id: "044"
title: 새 방송의 짧은 블라인드 청취 준비
status: Done
milestone: M4
domains: [REC, UI]
prd: [FR-15, FR-16, NFR-04, NFR-08, NFR-09, NFR-10]
depends_on: ["036", "043"]
---

# 044 새 방송의 짧은 블라인드 청취 준비

043은 개발상 오수락을 줄이지만 독립 음성 정답이 없어 서비스 승격할 수 없다.
기존036은 긴62챕터 전체 검수이며037은 예측을 보여줘 독립 평가에 재사용할 수 없다.
사용자는 실제 사람의 도움이 필요한 때만 요청하며 가능한 후속 단계는 모두 진행하도록 지시했다.

- R1(FR-15,NFR-10): 기존 개발 방송에 없는 공개 챕터 방송2개를 calibration/test로 영상 단위 분리하고 점수 없이20초×6개씩 동결한다.
  각 방송은 공개 노래 챕터4개+영상 전역 표본2개, 모델 점수·챕터 곡명을 검수 화면에서 숨긴다.
- R2(FR-16,NFR-10): 실제 청취/예측 미열람을 명시한 사람 판정만 append/fsync하고 기존036 검증기로 범위·곡ID·음성종류를 확인한다.
  토크/BGM/미확정을 구분하며 섞인20초는 미확정으로 남긴다. 같은 입력 재전송은 중복 저장하지 않는다.
- R3(NFR-04,NFR-08,NFR-09): 한 번에 한 항목의 iframe·짧은 판정·진행률·저장 실패/재시도·테마를 제공하고 오디오를 보관하지 않는다.
- R4(FR-15,NFR-10): 미검수를 자동 gold로 만들지 않고 완전한 사람 선언 자료만 봉인하며 작은 pilot를 서비스 합격 지표로 쓰지 않는다.
- R5(NFR-10): 수집 조건/코드/SHA/영상별 split/새 raw 거리 평가 조건/사람 작업과 후속 명령을 보존한다.
  모델 점수·test 라벨을 보기 전에 평가 조건을 고정해야 한다. 현재 스펙은 수집 준비이며 실제 인식 평가가 아니다.

|AC|Given/When/Then|R|티어|
|---|---|---|---|
|AC-1|새 방송2개·12개 비중복20초·405곡·고정split·출처SHA·금지 ID·재실행/변조 거절·예측/챕터 제목 미노출|R1|합성/실자료 실행|
|AC-2|명시적 선언/곡ID/종류/범위/hash를 검증해 저장·중복 재전송·재시작복구하며 잘못된 요청/Origin/경로를 거절|R2|실제 HTTP 합성 실행|
|AC-3|로딩/빈 항목/에러/정상/완료·iframe·자동저장·재시도·이전/건너뛰기·라이트/다크/375px가 동작|R3|브라우저 합성/실자료 확인|
|AC-4|미완료 봉인을 거절하고 전항목 사람 선언의 canonical review만 내용 hash로 봉인하며 synthetic 자료를 실제와 분리|R4|실제 HTTP 합성 실행|
|AC-5|MLflow 준비 run은 라벨/정확도 없이12개 조건·미검수 상태를 기록하고 사람이 할 최소 작업·후속 게이트가 명확|R5|실자료/문서|

미결 사항: 없음.
20초12개는 총240초의 음성 표본(판정 입력 시간 별도)이며 작은 사전 점검이다. 전수 SEG 검출/경계 평가는 별도 연속 라벨이 필요하다.
공식 raw 인덱스 재구축/신규 추론/서비스 합격 기준 선택/020/021/037 데이터 변경은 범위 밖이다.
이 단계 이후 실제 청취 정답 없이는 의미 있는 성능 판정을 이어갈 수 없으므로 준비를 완료한 뒤 사용자에게 청취만 요청한다.

## 검증 기록
## 최종 검증 (2026-11-23)

범위 `9ea226f94e1506c531c76b6e9b7a4c2035f23276..5ba49ba9df5bc089cb05f68927a2f7edfe110610`. ruff→format→mypy→unit→integration→coverage→e2e 고정 순서 통과.
All checks passed; 332 files already formatted; Success: no issues found in63 source files.
e2e 전8000/3000/8099 비어 있음·실제DB sources=[] 확인. 정식 blind e2e는임시packet/ephemeral port만사용하며서버를종료했다.
PANNs 기본 CPU 테스트 checkpoint 경로가 없어1skip이다. 이번 스펙에서 PANNs 재추론/신규 recognition 실행을 주장하지 않는다.

```text
============== 566 passed, 176 deselected, 8 warnings in 35.31s ===============
============== 170 passed, 572 deselected, 2 warnings in 14.94s ===============
736 passed, 6 deselected, 8 warnings in 63.65s (0:01:03)
========== 5 passed, 1 skipped, 736 deselected, 2 warnings in 19.69s ==========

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
src\setlister\pipeline\window_acceptance.py              61      0     20      0   100%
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
TOTAL                                                  2701      0    514      0   100%
```

|AC|실제로 실행한 검증|결과|
|---|---|---|
|AC-1|044-packet-check: 12창/240초/405곡·구영상 제외·split·비중복·반복/변조 거절|통과|
|AC-2|044-http-check 18개·test_blind_review_persists_attested_labels_and_seals_after_restart|통과|
|AC-3|합성 브라우저 검색/저장 실패·재시도/이동/미확정/봉인/목록 실패·빈 상태; 실제 두 영상·라이트/다크/375px·정확한 재생 종료|통과|
|AC-4|미완료 거절·봉인/재시작 정식 e2e; status split·동일 재실행·변조 거절|통과|
|AC-5|FINISHED 준비 run·12 inputs/0 expectations/12 preparation traces·추론0·같은run 재게시·원본 SHA·F backup|통과|


|태스크|RED / GREEN|해시|
|---|---|---|
|T1|N/A I/O / 실제12창·SHA·반복·변조|784832c|
|T2|N/A I/O / 합성 실제HTTP18 checks|81b480c|
|T3|N/A UI / 합성 전체 흐름·실제 iframe/반응형/콘솔|7286f7a|
|T3a|N/A T2에서 구현한 확인 테스트 / 새 정식 e2e1 passed|5c89565|
|T4|N/A I/O·문서 / MLflow·준비 상태·split 보호·백업|5ba49ba|


계약 대조: 새DB/앱API/Nextfrontend 변경없음.036 DTO/validate_review와037 audit_windows를 재사용했다.
도메인 Any/맨컬렉션/typeignore/API 역의존/불필요 추상화 추가없음. 새I/O/HTML 코드는 소스100% 커버리지 수치와 별도로 실실행 검증했다.
화면 증빙은.agent-reports/044-screenshots/{light,dark,mobile,mobile-light}.png에 보존했다.
실제 영상은무음으로PLAYING→정확한end ENDED를확인했고 곡명/가창 여부를 직접청취해확정하지않았다.


