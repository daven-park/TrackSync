# 034 실험 입력 스냅샷과 서비스 검증 프로토콜 — 완료 보고

2026-11-17. **실험 기록·검증 준비 도구는 완료했다. 독립 서비스 정확도 평가는 검수된 라벨이 필요하며 아직 완료하지 않았다.**
이번 시작점은033 완료 `1641a50`, 검증/보고서 작성 직전HEAD는`a189079`다.

## 단계별 결과

1. 정의: 사용자 요청에 따라033을3개 독립 에이전트가 감사하고 결과·근거를 `audit/`에 보존했다.
   FR14/15와NFR04/10을 기준으로034를 정의하고 기존 운영020·021과 분리했다.
2. 태스크: snapshot→protocol guard→실제 수락지표→MLflow→감사 정정→복구/검증 문서로 나눴다.
   독립 계약 리뷰의 동결 설정/라벨hash·검수근거 연결 지적을 반영했다.
3. 구현: 입력 사본 보존·split 및 검수선언 형식 검사·분모별 지표를TDD로 구현하고 MLflow3.18.0을 기존GPU환경에 추가했다.
   과거033을불완전legacy development로 가져오고 새 공개영상3개·62챕터 검수 자료를 준비했다.
4. 검증:551 passed·라인/브랜치100%, 실제MLflow API/사본다운로드·F:backup무결성까지 확인했다.
   보고서 작성 직전 `git status --porcelain=v1`은 빈 출력이었다.

## 감사에서 판별한 것

- 현재 벡터로033의45/46과52개 점수·순위를 재현했다. 같은 query/reference 벡터의 단순 복사 중복은0개였다.
  사후 정답표 수정·정답id로 임베딩을 생성한 코드 증거는 찾지 못했다. 이것으로 모든 원자료·학습중복의 무결성을 증명하지는 못한다.
- 100%는이미정답1위를맞힌45개중45개가threshold를넘은값이다. 실제52개는45정답·1오답수락·NONE6거절이다.
- CLEWS의 wholechapter max45/46은 첫20초24/46·중간20초25/46·끝20초5/46과 다르다.
  챕터 중앙281.5초에서best부분을찾는조건이며 짧은 실제가창의 독립 정확도는 아니다.
- 공식CLEWS raw 제곱유클리드/차원수 대신033은L2 cosine을썼다. 공식성능재현이나운영성능검증으로 인용하면 안 된다.
  raw norm이없어공식거리대조에는새추론이필요하고 기존cosine threshold를재사용하면안된다.
- 정답은모델실행전부터Git blob이동일하지만 title resolver/override를catalog와공유하고 독립청취기록·원API캐시·음원hash가없다.
  신경망전체실행전artistId규칙으로후보집합을바꿨고, 실제교체119곡을기존120에서정정했다.
- 세영상40고유곡·미등록4곡6챕터의같은개발자료로모델·임계값을선택했다. 서비스일반화·미등록곡거절보장은미확인이다.

감사 상세: [합본](audit/overview.md), [방법](audit/methodology.md), [데이터](audit/data.md), [공식모델](audit/models.md).

## 설치·실행·보존 결과

- MLflow **3.18.0**, E: SQLite `E:/TrackSync/experiments/mlflow/metadata.db`, run artifact `.../mlflow/artifacts`.
- 원래GPU69패키지 버전은 constraints로 유지했다. pip check 통과, torch2.7.1+cu126·CUDA·sm_61을 확인했다.
  기본venv·앱pyproject/uv.lock은 변경하지 않았다. 설치전/후 환경은 collector와historical package목록으로 구별한다.
- 최종 clean legacy import run **9c2fc734745a4357ad535e4d39dfc5f1**. snapshot25개를 실제 다운로드해바이트수·SHA확인.
  이전확인run3개도별도로보존해총4개다. collector revision19dff2a, source revision285339c,
  `dataset_role=development`, `provenance_complete=false`와 누락근거를 명시했다.
- run에는 catalog/answers/results·코드·model/checkpoint/config hash·historical/current packages·protocol/config/label digest와
  실제 query row/video 식별자 및지표가연결된다. 없는당시API/음원hash/검수근거를복원했다고주장하지않는다.
- MLflowhealth/UI경로/조회API는HTTP200,API정답45·오답1확인. UI를시각적으로렌더링검수한것은아니다.
  확인용서버는종료했으며 사용자는 [시작명령](../../docs/experiments.md#로컬-ui)으로127.0.0.1:5050에열수있다.
- MLflowtelemetry는현재importer/server에서명시적으로끄고autologging은사용하지않는다.
  최초설치확인용import에는기본telemetry설정이적용됐음을문서에남겼다. 실제run/입력은로컬에저장한다.
- F:백업 `F:\TrackSync\experiment-backups\20261117-211558`에SQLite integrity ok,4runs·사본100개SHA일치확인.
  repository.bundle의전체Git이력/HEAD19dff2a검증. E/F의물리적장애영역독립성·다른OS복구는미확인이다.
- 원본음원은snapshot/artifact허용대상이아니다. 모델가중치본체는run마다복제하지않고출처/hash를참조한다.
  DVC는대형파일버전이많아질때추가할선택지로문서화했으며이번에는설치하지않았다.

## 태스크별 RED / GREEN / 커밋

| 태스크 | RED | GREEN / VERIFY | 해시 |
|---|---|---|---|
| T1 snapshot | 모듈미구현 import 실패 | bytes/SHA·버전보존·금지파일·변조거절,530 passed100% |14a758b|
| T2 protocol | DTO/함수미구현 import 실패 | split중복·미검수test·설정/라벨hash·검수참조,546 passed100% |0bc481f|
| T3 actual metrics | DTO/함수미구현 import 실패 | 전체수락정밀도·SONG recall·NONE거절·빈분모,550 passed100% |1e667c3|
| T4 MLflow | N/A 스크립트 |설치호환성·run조회·25사본다운로드·HTTP서버,550 passed100% |e97267f|
| T5 감사정정 | N/A 문서 |119/119·기존데이터불변·공식거리/개발셋해석 |adf065c|
| T6 복구/평가문서 | N/A 문서·metadata |실제backup·run/입력·3영상62행·출처와검수상태 |6cf03d7|
| T7 환경파일대소문자 | .ENV.production.json거절전읽기시도 FileNotFound 실패 | 읽기전거절,28개파일테스트·551 passed100% |19dff2a|

## 최종 검증 원문·AC 대조

2026-11-17, 구현 검증 범위 `1641a50..19dff2a`. T1–T7 체크·커밋 후 깨끗한 작업 트리에서 시작했다.
백엔드 고정 순서 ruff check→format(257 files)→mypy(56 source files)→unit→integration→coverage→e2e 전 단계 exit0.
최종 계약 대조에서 Windows 대소문자 환경파일 거절을 T7 RED→GREEN으로 보강한 뒤 전체7단계를 다시 실행했다.

```text
============== 381 passed, 175 deselected, 8 warnings in 11.64s ===============
=============== 170 passed, 386 deselected, 2 warnings in 7.83s ===============
========== 4 passed, 1 skipped, 551 deselected, 2 warnings in 8.68s ===========
```

커버리지 원문 전체:

```text
Name                                            Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------------------
src\setlister\__init__.py                           0      0      0      0   100%
src\setlister\api\__init__.py                       0      0      0      0   100%
src\setlister\api\auth.py                          52      0      8      0   100%
src\setlister\api\e2e_session.py                   32      0      6      0   100%
src\setlister\api\main.py                          29      0      0      0   100%
src\setlister\api\ownership.py                     16      0      2      0   100%
src\setlister\api\routers\__init__.py               0      0      0      0   100%
src\setlister\api\routers\auth.py                  55      0      4      0   100%
src\setlister\api\routers\jobs.py                  95      0     16      0   100%
src\setlister\api\routers\songs.py                 17      0      2      0   100%
src\setlister\api\routers\timeline.py              13      0      0      0   100%
src\setlister\api\routers\tracks.py                34      0      2      0   100%
src\setlister\api\schemas.py                       80      0      0      0   100%
src\setlister\api\seed.py                          17      0      2      0   100%
src\setlister\catalog\__init__.py                   0      0      0      0   100%
src\setlister\catalog\answers.py                   75      0     14      0   100%
src\setlister\catalog\build.py                    170      0     56      0   100%
src\setlister\catalog\itunes.py                    96      0     12      0   100%
src\setlister\catalog\models.py                    36      0      0      0   100%
src\setlister\catalog\seed_catalog.py              25      0      6      0   100%
src\setlister\db\__init__.py                        0      0      0      0   100%
src\setlister\db\database.py                       22      0      4      0   100%
src\setlister\db\models.py                        109      0      0      0   100%
src\setlister\features\__init__.py                  0      0      0      0   100%
src\setlister\features\base.py                      8      0      0      0   100%
src\setlister\features\chroma.py                   18      0      2      0   100%
src\setlister\features\datacos_loader.py           17      0      6      0   100%
src\setlister\features\synthetic.py                26      0      2      0   100%
src\setlister\index\__init__.py                     0      0      0      0   100%
src\setlister\index\vector_store.py                59      0     18      0   100%
src\setlister\ingest\__init__.py                    0      0      0      0   100%
src\setlister\ingest\ffmpeg.py                     31      0      6      0   100%
src\setlister\ingest\orchestrator.py               33      0      6      0   100%
src\setlister\ingest\pipeline.py                   84      0      8      0   100%
src\setlister\ingest\resume.py                     40      0     10      0   100%
src\setlister\ingest\retry.py                      13      0      4      0   100%
src\setlister\ingest\size_check.py                 31      0      8      0   100%
src\setlister\ingest\youtube.py                    19      0      6      0   100%
src\setlister\pipeline\__init__.py                  0      0      0      0   100%
src\setlister\pipeline\build_catalog_index.py      83      0     16      0   100%
src\setlister\pipeline\build_reference_db.py       28      0      2      0   100%
src\setlister\pipeline\compare_audio.py            18      0      0      0   100%
src\setlister\pipeline\evaluate.py                 42      0     12      0   100%
src\setlister\pipeline\experiment_tracking.py     102      0     20      0   100%
src\setlister\pipeline\recognition_eval.py         87      0     20      0   100%
src\setlister\pipeline\segment_eval.py            127      0     20      0   100%
src\setlister\segmentation\__init__.py              0      0      0      0   100%
src\setlister\segmentation\audioset.py             50      0     14      0   100%
src\setlister\segmentation\frames.py               17      0      6      0   100%
src\setlister\segmentation\heuristic.py            34      0      2      0   100%
src\setlister\segmentation\panns.py                60      0      8      0   100%
src\setlister\segmentation\spans.py                40      0      8      0   100%
src\setlister\segmentation\store.py                21      0      0      0   100%
src\setlister\tracklist\__init__.py                 0      0      0      0   100%
src\setlister\tracklist\schemas.py                 50      0      4      0   100%
src\setlister\tracklist\service.py                 70      0     26      0   100%
-------------------------------------------------------------------------------------------
TOTAL                                            2181      0    368      0   100%
Required test coverage of 100% reached. Total coverage: 100.00%
551 passed, 5 deselected, 8 warnings in 26.06s
```

| AC | 실제 실행한 검사 | 결과 |
|---|---|---|
| AC-1 | `test_snapshot_input_preserves_bytes_and_versions` | unit PASSED |
| AC-2 | `test_snapshot_input_rejects_forbidden_or_corrupt_inputs` 7조건(audio/env/env_json/env_upper/outside/corrupt/empty_role) | unit PASSED |
| AC-3 | `test_protocol_digest_is_stable_for_valid_splits`, `test_protocol_rejects_leakage_and_unreviewed_tests` 15조건 | unit PASSED |
| AC-4 | `test_service_metrics_count_all_accepted_queries`, `test_service_metrics_keep_empty_denominators_null` 3조건 | unit PASSED |
| AC-5 | 033 legacy run의 development metrics/tags·CSV/행 순서·실제video·label SHA·코드·패키지·누락 확인, artifact25개 다운로드 SHA | 실행 PASS |
| AC-6 |119/119 Git diff·기존result불변·공식거리/개발셋/조건부fill/검수 미확인 문서 대조 | 문서 PASS |
| AC-7 | E: SQLite/artifacts, 실제 MLflow health/UI HTTP/run API200·45정답1오답조회, F:backup DB integrity와 artifact SHA 확인 | 실행 PASS |
| AC-8 | 개발/보정/test·검수·실제SEG·거리별 조건·지표분모·신규3영상62챕터미검수metadata/출처SHA 확인 | 문서/데이터 PASS |


MLflow3.18.0·torch2.7.1+cu126, 기존GPU69패키지 버전 불변·pip check·sm_61 확인.
최종 clean collector run `9c2fc734745a4357ad535e4d39dfc5f1`: source_revision285339c, collector_revision19dff2a17a12d4f538afeea8ce220d6482ab395a,
provenance_complete=false, snapshots25개 다운로드 SHA 일치. development 쿼리52개씩·실제 수락 지표를 원래R7과 분리해 저장했다.
초기 확인 run1298db20594d4904ba4c6a4602675686·531d304ef7144b03ac08387f82a937fa·670e12c7620b40179caf64fe0ff69c7d도 별도로 보존한다.
F: backup `F:\TrackSync\experiment-backups\20261117-211558`: SQLite integrity=ok, runs=4,
검증한artifact 사본=100. E/F의 물리적 장애영역 독립성 및 다른OS 복구는 확인하지 않았다.

앱API/DB/프론트·pyproject/uv.lock과 기존catalog/answers/results는 변경하지 않았다. MLflow import는scripts에만 있다.
실험 스크립트는mypy/coverage 밖·ruff 적용, 순수 모듈은라인/브랜치100%다. 새Any·맨컬렉션·type ignore·도메인→API 의존·단일구현추상화 없음.
프론트 변경이 없어034에서 프론트 검증을 재실행하지 않았다. 직전033은Vitest227·Playwright28·네커버리지100%였다(이번 실행 수치와 구분).
MLflow UI는HTTP200만 확인했으며 시각적 렌더링 검수는 하지 않았다. 앱UI 변경 스펙은 아니다.
기본DB sources=[]를읽기전용확인,3000/8000/8099포트비어있을때전용e2e DB/root·stub로실행했다. 자체서버는종료했다.
기존PANNs 실체크포인트E2E1개는미설치로SKIP다. MLflowWindows job backend는미지원경고가있지만Tracking은정상이다.

034 완료는 실험기록·검증준비 도구의 완료다. 신규공개영상3개의 라벨은unreviewed이며62개행에정답을임의로채우지않았다.
사용자는공개챕터영상선정을승인했지만라벨검수를승인한것은아니다. 독립청취·공식raw거리·실제SEG end-to-end평가는후속이며서비스정확도완료를주장하지않는다.


## 남은 서비스 평가 작업

사용자가 공개 챕터 영상 선정을 승인해 후보 3개의 메타데이터와 62행 [검수 CSV](../../docs/experiments/candidates/review-template.csv)를 보존했다.
이는 영상 선정 승인이며 정답 검수 승인은 아니다. 라벨·실제 가창 경계·곡 ID/NONE·검수자·시각·근거는 비어 있고, 상태는 모두 unreviewed다.
후보 음원을 받거나 인식 점수를 미리 조회하지 않았다.

다음은 이 자료의 독립 청취 검수 후 별도 서비스 평가 스펙에서 실제 PANNs SEG 후보·공식 CLEWS 거리 대조·독립 test를 수행하는 일이다.
현재 도구의 후보 단위 precision/recall은 미검출 곡·경계 오류까지 포함하는 end-to-end 지표와 다르다.
검수된 독립 정답 없이 서비스 성능을 확정하면 기존 문제를 반복하므로 그 수치를 임의로 만들지 않았다.

범위 밖/미확인: 020 운영 Recognizer 연결, 실제 PANNs 체크포인트(기존 E2E skip), 독립 test 정답·공식 raw 거리 재추론·학습 데이터 중복,
다른 가수 일반화, MLflow Windows jobs, 다른 OS 복구. Run 데이터를 외부 SaaS에 업로드하거나 원격 push/PR을 실행하지 않았다.

## 이번 흐름 커밋

보고서작성직전 `git log --oneline 1641a50..HEAD`:

```text
a189079 docs(spec): verify 034 experiment provenance and validation gates
19dff2a fix(pipeline): reject environment metadata names regardless of case
6cf03d7 docs(experiments): document reproducible runs and service validation
adf065c docs(evaluation): qualify the 033 findings after independent audit
e97267f feat(experiments): archive the 033 comparison in MLflow
1e667c3 feat(pipeline): report accepted-query precision and song recall
0bc481f feat(pipeline): guard evaluation splits and reviewed test labels
14a758b feat(pipeline): preserve experiment input snapshots by content hash
528fb72 docs(spec): bind 034 protocols to frozen inputs and review evidence
eaeda79 docs(spec): plan 034 tasks
f0b25b0 docs(spec): define 034 experiment provenance and validation gates
```

최종보고서자체커밋은위목록다음에추가된다. 모든커밋은로컬이며기존033원격HEAD1641a50은유지했다.
보고서작성직전깨끗한작업트리였으며보고서커밋뒤에도다시확인한다.
