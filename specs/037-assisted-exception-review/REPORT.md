# 037 실행 보고

2026-11-21. 사용자의 “전수 검수가 복잡하므로 문제가 의심되는 것만 확인” 요청에 따라
자동 초안·예외 목록·원클릭 저장을 구현했다. 036의 전수 독립 검수 모드는 보존하고 간편 모드의62개 완료 조건을 없앴다.
실제 청취 정답이나 서비스 정확도를 만들어 채우지 않았다.

## 실제 분석

| 영상 | 길이(초) |600초 청크|PANNs 후보|확인 필요|자동 초안|곡명 보류|
|---|---:|---:|---:|---:|---:|---:|
|MNGY0OSDY0I|19545|33|35|3|0|32|
|iStEwGIhjDo|23697|40|41|5|2|34|
|cEcuK4Wb7FI|7769|13|7|0|0|7|
|합계|51011|86|83|8|2|73|

수치는 초기 자동 분류다. 인식 후보83개는 과거의 공개 챕터62개와 다른 분모다.
확인 필요8개만 기본 목록에 두며 자동 초안2개·곡명을 비운 보류73개·선택형30초 표본9개는 별도 목록이다.
인계 확인 시 실제 사용자 action0개였고 합성 UI 판정은 별도 디렉터리/포트/MLflow 실험으로 분리했다.
미확정은 NONE으로 바꾸지 않는다. 자동 초안도 human confirmed가 아니다.

모델은 PANNs 운영 매핑(singing0.05/speech0.1, smooth1초, music_is_singing=false),
merge gap10초·candidate MIN30초, CLEWS/CQTNet 기존 normalized cosine 인덱스400곡,
20초 창/10초 간격·float32·seed33다. primary CLEWS0.6362808346748352,
margin0.05·window agreement0.7은 초안 규칙이며 새 정답을 보고 보정하지 않았다.
CQTNet은 점수 임계값 없이 top1 비교에 쓴다. 계약의 두 번째 threshold 문구는 실제 보조 비교 역할에 맞게 정정했다.
기존033의 공식 거리와 다른 진단 조건이라는 한계가 그대로 남는다.

GTX1080 8GB·torch2.7.1+cu126으로 실제 실행했다. GPU 환경에 panns-inference0.1.1/torchlibrosa0.1.0만 추가했고
기존125개 버전을 유지했다. PANNs 공식 체크포인트 publisher MD5와 SHA256,527개 클래스 CSV SHA를 확인했다.
PANNs cache 누적 elapsed454.854초, 최종 후보 record의 두 모델 처리 누적87.969초다.
이는 청크/최종 후보별 저장 타이머 합이며 다운로드·프로세스/모델 로드·초기 smoke/재실행을 포함한 전체 wall time이나 서비스 SLA가 아니다.

원본 오디오 SHA:

|영상|SHA256|
|---|---|
|MNGY0OSDY0I|65a2aa275ffcb916026301369fe5ec82b3fae96c269832c3eb588982230909f3|
|iStEwGIhjDo|e712e4042526101496d58c7fd803ab4fc6ae4284c3cfa06124cdefa4f344b1aa|
|cEcuK4Wb7FI|c313c0c1e8962fc0afd6538a90ecbbba914ece55942110852ab32665d7da82c1|

분석 완료 후 audio/temporary가 비었음을 확인했다. frame 확률·두 모델 query·decoded WAV SHA·검색 창·점수·설정·패키지·버전별 코드를 남겼다.
83개 query vector에서 두 모델의 top5를 다시 계산해 ID/점수가 저장 결과와 일치했다.
catalog/기존 answers/configuration SHA와 Sony codeCommit517de186… 및 작업 트리 깨끗함을 대조했다.
원본036 packet SHA e7d540472a85176959320d33b38ab2bc910c9fd0705ccd4837167d17a62cec35도 유지됐다.
실행기는 새 방송의 정답을 읽지 않는다. `recognition_gold_available=false`를 실행 영수증에 남긴다.

첫 토크 영상 preflight 뒤 query vector 보존을 추가하면서 같은 SHA 오디오를 다시 받아7개 후보만 재실행했다.
새 정답·threshold를 사용하지 않았으며 두 실행 코드/로그를 보존했다. 청크 resume는 cache를 재사용했다.
별도 합성 workspace에서 미완료 segmentation의 recognition 오류를 실제 발생시켜 processing_error로 남는지 확인했다.
토크 영상 마지막 청크의 `Error parsing Opus packet header` 메시지는 삭제하지 않고 원문 로그에 보존했다.
ffmpeg exit0·길이 검증은 통과했다. 말미의 청취 품질은 확인하지 못했다.

## 화면과 저장

현재 주소는 http://127.0.0.1:8765/ 이다. 같은 origin의 /legacy/에 이전036 화면/packet을 제공한다.
이전 localStorage 키를 읽거나 변경하지 않는다. 실제 확인 당시 해당 브라우저에 이전 blind-review 키는 없었다.
새 판정은 E:/TrackSync/experiments/review-037/actions.jsonl에 append/flush/fsync한다.
변경도 덮어쓰기 대신 새 action이며 최신 action으로 화면 상태를 계산한다.

기본 화면은 한 항목·짧은 재생·곡명·간단한 사유·네 가지 버튼이다. 점수/시간은 고급 펼치기에 둔다.
교정할 때만400곡 검색을 열며 이름·근거·JSON 저장을 매번 요구하지 않는다.
판정 기록은 교정한 실제 곡명/비가창/미확정을 표시한다. 자동 목록의 미검수 수와 사람 판정을 구분한다.
서버 연결 실패에서 임의의0을 채우지 않고 다시 연결을 제공한다. 저장 확인 실패는 항목을 유지하며 재확인을 안내한다.
변화 없는 polling은 카드/재생/입력/고급 펼치기를 다시 만들지 않는다.

합성 포트8766에서 확인/곡 교정/노래 아님/모르겠어요·자동 저장/재시작 복원·빈 목록·표본 판정·다운로드를 직접 확인했다.
서버 중단 뒤 저장 확인 실패, state500 뒤 초기 오류/다시 연결도 확인했다.
표본에는 모델 제안이 노출되지 않았고 미확정은 정답 음성으로 바뀌지 않았다.
라이트/다크·375px에서 가로 overflow가 없었다(scrollWidth=innerWidth=375).
실제 화면에는8/2/73·후보83·사용자 판정0이 보였고 콘솔 entry0을 확인했다.
YouTube seek 링크/구간 iframe 생성은 확인했으나 도구로 실제 음성을 청취해 곡명을 확정하지는 않았다.

## MLflow 계보

실제 run ed176f9d78b246118f5874436033137d,
Dataset d-b22d5b29de31436a8d1a5eb73f179164: 기대 정답 없는83개 입력,
recorded_output trace83개, 기본 증거306개 SHA 대조, 추가 실행 로그/도구 코드33개를 보존했다.
Trace 게시 시각은 추론 재실행 시각으로 소급하지 않았다. recognition_scored=false다.

action은 로컬 저장 후 같은 run의 사본/판정 수/trace feedback으로 비동기 연결한다.
실제는 HUMAN, 합성은 CODE source이며 synthetic CODE feedback4개를 SDK로 대조했다.
합성 offline 시험에서 MLflow 연결 실패가 action 저장을 취소하지 않고 sync 오류만 남는지 확인했다.
표본은 action artifact에 남는다. 자동 제안을 독립 expectation으로 채우지 않는다.
모든 새 자료는 assisted_review·eligible_for_independent_test=false,
사람 판정도 displayed_window_identity_only다. 전체 가창 경계 검증과 독립 정답 검수는 별개다.

## 수용 기준 대조

| AC | 확인 | 결과 |
|---|---|---|
|AC-1|test_assisted_review triage 경계/저점수/모델·창 충돌/유효성|통과|
|AC-2|같은 파일 audit 재현/시간층/예산 검증, 실제 추론 전9개 고정|통과|
|AC-3|같은 파일 action 검증 및 합성 HTTP state/export/append/readback/400/403/404|통과|
|AC-4|3영상·86청크·83후보 실제 두 모델 실행/재개/오류 분리·vector 재계산·audio 삭제|통과|
|AC-5|합성 UI 네 판정·교정·복원·저장 오류·모바일/테마, 실제8/2/73 화면|통과|
|AC-6|원본 SHA/legacy 보존·assisted scope·MLflow 무정답 Dataset/recorded trace·CODE feedback·백업|통과|

## 태스크와 결정

|태스크|RED / GREEN|커밋|
|---|---|---|
|T1|import RED·margin 경계 RED / triage GREEN|30493c8|
|T2|import RED / audit GREEN|112dd9b|
|T3|import RED / action GREEN|100eb8f|
|T4|N/A ML/I/O / 실제 다운로드·분류·두 모델·resume·오류 분리|f577258|
|T5|N/A I/O / 합성 HTTP·append/readback·legacy|83fe332|
|T6|N/A 실제 실행 / 83 query 재현·MLflow 근거 대조|9d5ff8e|
|T7|N/A UI / 실제·합성 화면과 저장·feedback·offline|9cbea2b|
|T8|N/A 문서/실행 / 방식·한계·원본·백업 정리|b90ea21|

내가 내린 결정: 원클릭은 짧은 재생 부분의 곡 동일성 확인으로 한정했다. 약한 곡명은 자동 보류하고 검수를 강제하지 않았다.
낮은 primary 점수는 NONE으로 만들지 않았다. 이름은 local_operator 기본값을 쓰되 실제 청취를 자동 주장하지 않는다.
새 공개영상은 assisted 자료로 전환하고 독립 test 역할을 승계하지 않았다. 사전 고정 표본9개는 선택형이다.
앱 API/DB/프론트/lock·모델 재학습·LLM 호출·020/021은 변경하지 않았다. 로컬 커밋만 했다.

범위 밖/확인 못 한 것: 실제 오디오의 독립 곡명·가창 경계, 모델의 공통 오답/미검출,
보류73개의 원인별 분해(카탈로그 밖/미검출/오인식), 공식 거리 조건의 서비스 보정, 전체 서비스 precision/recall.
예외8개 판정만으로 서비스 정확도나 초기 세 단계 전체 완료를 주장하지 않는다.
다음은 간편 판정과 보류 원인 진단·별도 독립 검증 설계이며020은 결과를 보고 별도로 결정한다.

## 백업

F:/TrackSync/experiment-backups/20261121-124038-037:
SQLite online backup integrity ok·13run·1008파일 SHA 일치. 원본/임시 오디오는 복사하지 않았다.
036/037 자료와 MLflow DB/artifacts/코드·실행 기록을 함께 보존했다. 브라우저 localStorage 자체는 백업하지 않았다.
E:/F:의 물리적 장애영역 독립성과 다른 호스트 복구는 확인하지 않았다.
최종 고정7단계의 원문 수치와 커버리지 표는 spec.md 검증 기록 및 .agent-reports/037.md에 추가한다.

## 최종 고정7단계 검증

2026-11-21. 정의 Ready·태스크 Planned·T1–T8 구현 완료 후 깨끗한 작업 트리 b90ea21에서
고정7단계 ruff→format→mypy→unit→integration→coverage→e2e를 순서대로 실행했다.
ruff 통과, format280파일, mypy59 source files. E2E 전8000/3000/8099 비점유·실제 DB sources=[]를 read-only로 확인했다.
PANNs e2e1개는 기본 경로 checkpoint 부재로 skip이다. 별도 GPU 실제 추론86청크/83후보를 이 skip과 구분한다.

```text
============== 466 passed, 175 deselected, 8 warnings in 31.70s ===============
============== 170 passed, 471 deselected, 2 warnings in 18.00s ===============
636 passed, 5 deselected, 8 warnings in 47.63s
========== 4 passed, 1 skipped, 636 deselected, 2 warnings in 15.57s ==========
```

파일별 src 라인/브랜치 커버리지 원문:

```text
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
src\setlister\catalog\itunes.py                          96      0     12      0   100%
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
TOTAL                                                  2400      0    448      0   100%
```

| AC | 확인 | 결과 |
|---|---|---|
|AC-1|test_assisted_review triage 경계/저점수/모델·창 충돌/유효성|통과|
|AC-2|같은 파일 audit 재현/시간층/예산 검증, 실제 추론 전9개 고정|통과|
|AC-3|같은 파일 action 검증 및 합성 HTTP state/export/append/readback/400/403/404|통과|
|AC-4|3영상·86청크·83후보 실제 두 모델 실행/재개/오류 분리·vector 재계산·audio 삭제|통과|
|AC-5|합성 UI 네 판정·교정·복원·저장 오류·모바일/테마, 실제8/2/73 화면|통과|
|AC-6|원본 SHA/legacy 보존·assisted scope·MLflow 무정답 Dataset/recorded trace·CODE feedback·백업|통과|

계약 대조: 순수 DTO/triage는 MLflow/torch/웹 의존이 없고 Any/맨 컬렉션/type ignore/도메인→API 의존이 없다.
앱 API/ERD/DB/프론트/lock 변경 없음. 앱 프론트 파이프라인은 미실행이며 scripts HTML은 Node syntax check와 브라우저로 검증했다.
합성 API/브라우저 네 판정·교정·재개·export·저장/초기 오류·audit·light/dark/375px 검증과 실제8/2/73 화면·콘솔 entry0 확인.
실제 정답 청취는 수행하지 않았다. auto_suggested/auto_deferred/user action/unsure/error 계보를 분리한다.
037 export가036 blind ReviewDocument로 검증되지 않는지도 확인했다.
MLflow 실제83 trace/무정답 Dataset/306 artifact SHA·추가 로그/코드33개·합성 CODE feedback4개를 대조했다.
F:/TrackSync/experiment-backups/20261121-124038-037: integrity ok·13run·1008파일 SHA 일치, 원본 audio 미복사.
기존036 packet/카탈로그/answers/configuration/Sony commit을 보존했다. E:/F: 물리 독립성과 타 호스트 복구는 미확인.
현재 검수8765·MLflow5050은 사용자용으로 유지한다. 실제 사용자 action은 합성 시험으로 만들지 않았다.
다음: 예외 간편 판정→보류 원인 진단·별도 독립 검증 설계→020 연결 결정. 037 Done은 간편 도구/자동 분석 완료이며
독립 서비스 정확도 확정·020/021·초기 요청된 서비스 연결 세 단계 전체 완료를 뜻하지 않는다.
