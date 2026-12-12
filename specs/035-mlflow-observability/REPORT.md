# 035 실행 연결 보고

2026-11-17~18, Windows 로컬 MLflow3.18.0. [운영/재현 문서](../../docs/experiments.md).
Dataset·Traces·Evaluation runs·Dashboard·Judges·Issues를 실제 로컬 자료에 연결했다.

## 실제 실행 근거

- 개발 Dataset `d-c2b68b3db4e74e8fba820afedc6a3209`:52개, native digest02decd81.
- draft Dataset `d-bb2f9a26e8984ffaaa4a36b9907cda5d`:62개, native digest38dc3252. 기대값/예측 없음.
- 최초 null Dataset `d-e2afa772ec2c4e38b0bd223f074ec80d`는 superseded. 실패 run도 보존.
- 대표 Trace `tr-671cda02c6aba43b8204f8eaf54d1427`: ID 즉시 저장, 외부timeout60초 readback6.1초,
  root/cache load/cosine retrieval/threshold decision4개 span, 시각·experiment·입출력 일치.
- 4모델×52쿼리의 실제 캐시 검색208개 Trace, 코드 Feedback254×4=1,016개를 persisted get_trace로 대조.
- 4개 run의 top1/top5와034 legacy actual 지표9종 모두 일치. 입력artifact48개 다운로드 SHA/size 일치.
- Native Judge `retrieval_assessment_v1`, Custom code Version1. 저장된 함수 재구성 후 SONG/NONE 예제 검증. 자동 monitor OFF.
- Issue `iss-8e0844c91c904e319afc1138ffd94b0b`: row13, 실제 CLEWS 오답 수락 Trace1개와 검색/판정 span 근거.
  source CODE, severity medium, pending(Open). 자동 LLM issue discovery는 수행하지 않음.

| 모델 | run | top1 | top5 | 정답 수락 | 오답 수락 | 거절 |
|---|---|---:|---:|---:|---:|---:|
| chroma@0 | `7c467205712f4eaea3e9394c50d383bf` |7/46|12/46|2|0|50|
| Discogs-VINet | `1cd9b6ccad1c45b192e53638cabc73ce` |18/46|25/46|1|0|51|
| CQTNet | `341762ed66f046f7ae2a5f1e2ab1e731` |32/46|41/46|24|0|28|
| CLEWS | `dae3a64286504761974a89d1aeb83382` |45/46|46/46|45|1|6|

## 결정과 제한

실제 새 검색 요청만 계측했다. 과거033 실행의 Trace를 생성하지 않았다. 검색은 정답/챕터 제목을 입력받지 않고
cached query_index로 기존 벡터를 선택한다. 정답은 scorer만 사용한다. 기존 챕터 경계와 같은 개발셋/임계값은 그대로다.
추가학습·모델 추론·음원 다운로드/디코딩·SEG·미검수 후보 점수 조회·020/021 구현은 하지 않았다.
독립 서비스 정확도 검증은 다음 단계다. 코드 Judge와 pending Issue는 청취 검수를 대신하지 않는다.

MLflow3.18의 최상위 null Expectation 오류를 실제 확인해 명시적 NONE을 recognition_target 객체 안에 저장했다.
미검수 Dataset에는 expectations를 만들지 않았다. collector_dirty=true와 실제 실행 코드 artifact를 보존했다.
초기 실행 manifest의 original-results.json은 논리별칭이고 실제 artifact 파일명은 results.json이다. verify stage가 이 별칭을 해석해 SHA를 확인한다.
Dashboard Quality boolean 값은 count 중심이다. 비율은 Evaluation runs의 /mean·service.*로 확인한다.
latency는 계측/로깅/동시실행 영향이 있는 캐시 검색 시간이며 모델 추론 처리시간이 아니다.
MLflow Windows background job 제한 때문에 자동 monitor/discovery를 사용하지 않고 offline 평가를 썼다.

## UI와 백업

Orca browser에서 Dataset62records·빈 expectations, 평가4run 표·mean/service 지표,
Traces 입출력, Dashboard Usage/Quality, Custom code Judge Version1/OFF, Issue1trace·evidence를 확인했다.
스크린샷은 gitignore된 `.agent-reports/035/`에 보존한다. 앱 UI 자체를 바꾸지 않아 프론트 파이프라인은 재실행하지 않는다.

MLflow 서버는 기존 E: SQLite/파일과127.0.0.1:5050을 유지하고 custom scorer opt-in 후 재시작했다.
Orca MLflow 터미널에서 계속 실행 중이다. Docker/상주 서비스 등록은 하지 않았다.
`F:/TrackSync/experiment-backups/20261118-001018`: SQLite integrity_check ok,10run,240개 파일 SHA 확인.
`repository-035-61685d8.bundle`: 전체 Git 이력 검증. E/F 물리적 장애영역 독립성과 다른 호스트 복구는 확인 못 함.

## 수용 기준

| AC | 검증 | 결과 |
|---|---|---|
| AC-1 | test_expected_query_requires_explicit_label | 통과 |
| AC-2 | test_assess_retrieval_distinguishes_rank_and_acceptance (6 cases) | 통과 |
| AC-3 | datasets stage+native get_dataset/to_df |52/62·draft 기대값 없음|
| AC-4 | smoke→timeout60 verify-smoke |4span·ID·시각·실험·입출력 일치|
| AC-5 | evaluate4개→verify→judge |208trace·1,016feedback·48artifact·과거 지표 일치·registry v1|
| AC-6 | Orca UI+SQLite backup+SHA |표시 확인·10run·240파일|
| AC-7 | issues stage+IssueReference+Orca evidence |pending1건·실제2span 연결|

최종 고정7단계·커버리지 원문·커밋 목록은 [spec.md 검증 기록](spec.md)과 로컬 `.agent-reports/035.md`에 기록한다.

2026-11-18 고정7단계 모두 통과: ruff check·format265파일·mypy57파일,
unit388 passed, integration170 passed, coverage558 passed/5 deselected,
E2E4 passed/1 skipped(PANNs checkpoint 부재). 커버리지 TOTAL2209문장/누락0/368브랜치/부분0/100%.
앱 프론트는 변경하지 않아 이번 파이프라인에서 재실행하지 않았다. MLflow UI의6개 메뉴는 별도로 실제 확인했다.

태스크 커밋: T1 fa17571(RED→7 passed), T2 f0bd95b(native Dataset), T3 dba33ba(persisted trace),
T4 3a73a9b(offline evaluation), T5 9fc91fc(code Judge), T6 61685d8(Issue), T7 b083338(UI/복구 문서).
다음 차례는 독립 라벨 검수→후속 서비스 평가 스펙→020 연결 결정이다. 로컬 커밋만 수행했다.
