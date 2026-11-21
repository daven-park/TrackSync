# 039 검수 중 온라인 곡 검색과 추가

2026-11-21. 사용자가 목록에 없는 들린 곡을 검색해서 추가하도록 요청했다.
기존 iTunes Search/Lookup 클라이언트를 확장하고 검수 UI·판정·export·MLflow에 연결했다.

## 사용 결과와 보존 범위

`다른 곡이에요/곡을 알아요` → 제목/가수 입력 → 국가(기본 미국) → 온라인 검색 → 앨범 확인 →
추가하고 이 곡으로 저장. 기존 provider ID는 별칭 s015 등을 포함한 기존 ID를 재사용한다.
추가 곡은 별도 목록에 유지하고 다른 구간/재시작 후에도 선택할 수 있다.
프리뷰 없음도 명시하며 metadata만으로 교정할 수 있다. 검색/취소 중 iframe을 교체하지 않는다.

등록 대기는 `registration_pending`이다. 원래400곡 catalog/config·레퍼런스·83개 후보·점수는 그대로다.
새 곡을 정답에 맞춰 원래 인식 후보에 소급 투입하거나 과거 성적을 고치지 않았다.
학습·오디오 취득·임베딩/인덱스 재빌드·020/021 구현은 하지 않았다.
실제 검수는 assisted_review이며 independent test가 아니다.

서버가 browser의 임의 title/artist를 받지 않고 선택 track ID를 Lookup으로 확인한다.
검증한 metadata·추가 시각·원래 packet SHA·provider response SHA를 catalog-additions.jsonl에 append/fsync한다.
공개 metadata 응답 원문 bytes/hash/요청 URL/시각/HTTP 상태는 receipts/catalog-http에 보존한다.
등록 요청을 직렬화하고 metadata 읽기는 별도 잠금으로 처리한다. 동시 같은 곡 추가는 한 record만 남긴다.
성공 검색 cache600초와 기존3초 요청 간격을 재사용한다. 장애를 결과 없음으로 cache하지 않는다.

export에는 기존+추가 catalog와 catalog_additions/current_catalog_version/inference_catalog_size/
reference_registration_pending을 넣는다. MLflow action artifact는 추가 metadata와 target 원래 포함 여부를,
native feedback은 version/원래 포함 여부/대기 상태를 보존한다. 판정이 없어도 추가만 있으면 동기화한다.
ReviewAction schema37과 기존 action SHA는 그대로다. MLflow 장애와 판정 실패가 이미 저장된 metadata를 취소하지 않는다.

## 실제 확인과 합성 시험 구분

- 실제 provider `윤하 혜성` 미국 검색20곡과 `Rick Astley Never Gonna Give You Up` 검색/Lookup을 실행했다.
  검색 순위를 정답으로 자동 승인하지 않았다. 앨범/반주곡/다른 곡도 그대로 선택지에 보여준다.
- real8765 서버에는 검색만 실행했다. 시험 metadata/판정은 E:/TrackSync/experiments/review-039-ui-fixture에 한정했다.
  실제 사용자 판정을 대신 작성하지 않았다.
- 별도 fixture에서 새 곡 혜성 추가→현재 항목 교정→기록 표시, 전체 서버 재시작→추가 곡 재검색→다른 표본 교정을 확인했다.
- 합성 provider/HTTP에서 입력400·외부Origin403·Lookup없음404·provider장애502·기존ID 재사용·추가ID correct/
  confirm 제한·export401곡/inference400·동시중복·cache만료·응답SHA·느린 요청 중 metadata 읽기를 확인했다.
- 브라우저에서 합성 fetch 응답을 주입해 empty/error/지연 응답 무시/프리뷰없음/추가 성공 후 판정 실패를 확인했다.
  partial failure가 추가 metadata를 유지하고 다시 저장 버튼을 제공한다. 합성 주입은 시험 종료 후 제거했다.
- 실제 검색 중 같은 iframe 유지, 취소 후 같은 iframe, 라이트/다크375px 가로 overflow 없음과 console errors0을 확인했다.
  `.agent-reports/039-online-{light,dark}-375.png` 및 E:review-039에 화면 증거를 남겼다.
- 합성 MLflow experiment2 tooling-validation의 run cf300b3612724b42ae351b947b318eed,
  trace tr-99a6084a405fe2709c022e37f0d38eb3, dataset d-df078a2b10794e288360c587bb94aab7을 만들었다.
  metadata-only0판정 동기화와 실제 trace CODE feedback을 확인했다. 실제 HUMAN/서비스 정확도로 표시하지 않았다.

## 보존 검사와 백업

2026-11-21T08:19:10Z에 catalog/config/83후보/036packet/answers/두 reference 등89파일 SHA가 모두 같았다.
기존 action bytes prefix를 보존했고 당시 실제 action0·추가곡0이었다. 이후 사용자 입력을 허용하며 0으로 되돌리지 않는다.
E:/TrackSync/experiments/review-039에 코드/합성 실행 로그/화면/보존 검사 증거를 모았다.
F:/TrackSync/experiment-backups/20261121-171910-039에 SQLite online backup integrity ok·14run·1128파일 SHA를 확인했다.
음원·브라우저 localStorage는 복사하지 않았다. E:/F: 물리적 독립과 타 호스트 복구는 확인하지 않았다.

## 결정과 제한

추가 곡은 원래 인식 카탈로그와 별도 version으로 남기는 방식으로 정했다. 서버가 provider metadata를 검증하고
사용자가 album/version을 선택한다. API 없는 가수/곡·검색 국가별 미제공 곡의 자유 입력은 이번 범위 밖이다.
자동 인식 반영은 후속 레퍼런스/인덱스 스펙이 필요하다. 검수의 실제 곡명·전체 가창 경계를 에이전트가 청취 검증하지 않았다.
자동 분류8/2/73은 정답 수나 서비스 정확도가 아니다. 추가 곡으로 과거400곡 정확도를 재계산하지 않는다.

T3 최초 RED 명령이 아직 실행 중인데 구현을 먼저 적용한 순서 오류가 있었다. 첫 로그가3passed여서 RED로 인정하지 않았다.
그 uncommitted method만 제거해3failed AttributeError를 실제 확인하고 다시 구현해53passed 후 전체661passed를 확인했다.
원래 로그와 확인 RED/GREEN 로그를 모두 보존한다.

최종 고정7단계 원문 결과와 AC/태스크/커밋 표는 아래 검증 기록 및 spec.md/.agent-reports/039.md에 기록한다.

근거: [Apple Search API](https://performance-partners.apple.com/search-api),
[039 계약](contract.md). 다음은 예외 검수·보류 원인 진단과 별도 독립 평가 설계이며020/021 보류는 유지한다.

## 최종 검증 기록 (2026-11-21)

커밋 범위 `4af30b3f64708eb67e705261e92bc1f14025310f..f33eaf9ec1436f97c50f4597ab438e4e64269615`. 고정7단계 ruff→format→mypy→unit→integration→coverage→e2e 통과.
ruff All checks passed;291 files already formatted;Success: no issues found in60 source files.
앱 frontend/lock/DB는 변경하지 않았으므로 프론트 파이프라인은 실행하지 않았다. 실험 HTML은 Node syntax와 Orca 브라우저로 검증했다.
e2e의1skip은 기본 경로의 PANNs 체크포인트 미설치다. 모델 검증/추론을 새로 한 것으로 표시하지 않는다.

```text
============== 491 passed, 175 deselected, 8 warnings in 12.16s ===============
=============== 170 passed, 496 deselected, 2 warnings in 8.72s ===============
661 passed, 5 deselected, 8 warnings in 26.57s
========== 4 passed, 1 skipped, 661 deselected, 2 warnings in 9.76s ===========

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
TOTAL                                                  2469      0    462      0   100%
```

| AC | 실행한 검증 | 결과 |
|---|---|---|
|AC-1|test_review_catalog_metadata*·test_search_tracks* / store·HTTP·실제검색·브라우저empty/error|통과|
|AC-2|test_review_catalog_deduplicates_and_versions·versions_are_stable_and_bound_to_inputs / HTTP Lookup·위조/중복·동시추가|통과|
|AC-3|브라우저 혜성 추가/교정/기록→서버 재시작→다른 표본에 추가곡 저장 / partial failure / same iframe|통과|
|AC-4|89입력 SHA 동일·기존action prefix·pending badge / inference catalog400 / 원래83후보 유지|통과|
|AC-5|raw response SHA/receipt·export metadata/version·metadata-only MLflow·CODE nativefeedback·F backup|통과|
|AC-6|unit 입력/오류 / HTTP400·403·404·502 / UI 오류·stale·취소·프리뷰없음|통과|


|태스크|RED / GREEN|커밋|
|---|---|---|
|T1|20invalid/preview metadata RED→GREEN|0a4158e|
|T2|missing functions RED→GREEN|c74248b|
|T3|confirmed3failed AttributeError→53passed|33055ca|
|T4|RED N/A I/O / provider·dedup·cache·receipt GREEN|f9d4943|
|T5|RED N/A I/O / HTTP·metadata-only MLflow·CODE feedback GREEN|9a331b3|
|T6|RED N/A UI / real search·negative injection·restart·375 GREEN|780997d|
|T7|RED N/A docs / 89SHA·prefix·F backup GREEN|f33eaf9|


계약 검토: GET/POST 입력·상태·화면 상태·metadata/version·action37·원래400곡 경계가 계약과 일치한다.
새 src에 Any/맨 컬렉션/type ignore·도메인→API 의존·구현 하나뿐인 추상화 없음.
375px 라이트/다크 스크린샷을 직접 열어 확인했다. 브라우저 console errors0이며 외부 장애/부분실패는 합성 주입과 구분했다.
실제곡/전체 가창 경계 청취 검증·자동 인식 추가 반영·서로 다른 호스트 복구는 확인하지 않았다.
