---
id: "034"
title: 실험 입력 스냅샷과 서비스 검증 프로토콜
status: Done
milestone: M4
domains: [REC, SEG]
prd: [FR-14, FR-15, NFR-01, NFR-04, NFR-10]
depends_on: ["018", "019", "032", "033"]
---

# 034 실험 입력 스냅샷과 서비스 검증 프로토콜

## 배경

033의 캐시 점수는 재현되지만 독립 감사에서 다음 문제가 드러났다. fill100%는 성공한45개 중 유지율이고,
긴 정답 챕터 max검색은 실제 SEG 후보 정확도가 아니다. CLEWS의 공식 raw Euclidean 대신 단위코사인을 썼고,
같은 자료로 모델·임계값을 골랐다. 정답을 사후 바꾼 증거는 없지만 원본 API 응답·음원 hash·독립 청취 검수 기록이 없어
원자료 생성 전 과정은 감사할 수 없다. 기존120곡 교체 기록도119곡으로 정정해야 한다.

사용자는 독립 에이전트 감사에 이어 서비스 정확도 검증에 필요한 작업과 MLflow 등 기록 도구 구성을 요청했다.
이번 스펙은 새로운 성능 수치를 만들기 전에 입력·코드·모델을 보존하는 도구와 검증 게이트를 만든다.
MLflow는 실험용 GPU 환경에만 설치하고 앱의 pyproject.toml·uv.lock·DB 스키마는 바꾸지 않는다.

## 사용자 스토리

- 개발자로서 한 run이 쓴 카탈로그·라벨·설정·코드·모델을 artifact와 SHA-256으로 대조하고 싶다.
- 평가자로서 개발셋이나 미검수 라벨을 최종 서비스 테스트로 잘못 보고하지 못하게 하고 싶다.
- 과거 결과를 감사할 때 복원할 수 없는 근거는 누락으로 명시하고 원래 결과를 유지하고 싶다.

## 요구사항

- R1. 입력을 파일 목록으로 명시하고 CSV·JSON·YAML·Markdown·텍스트만 content-addressed snapshot으로 복사해
  역할·원본 경로·상대 snapshot경로·바이트수·SHA-256을 기록한다. 오디오·비밀·경로 이탈·변경된 기존 snapshot은 거절한다. (FR-15, NFR-04)
- R2. 프로토콜은 이름·버전·가설·거리·청크·평가 단위·개발/보정/테스트 영상과 라벨 검수 상태를 담는다.
  서로 다른 split의 video id가 겹치면 거절하고 최종 test는 reviewed 라벨만 허용한다.
  라벨 snapshot·동결 catalog/model/checkpoint/threshold 설정의 hash와 검수/보정 기록 참조를 포함해 정규형 protocol hash를 기록한다.
  같은 곡의 다른 연주는 closed-set 검색에서 허용하되 영상 중복과 구별한다. 선언된 검수 상태가 실제 청취를 증명하지는 않는다. (FR-14, FR-15, NFR-10)
- R3. 실제 쿼리별 정답·예측·수락 여부로 정답 수락·오답 수락·거절·등록곡 정답수락률·수락정밀도·NONE거절률을 낸다.
  1위 정답만 양성으로 삼는 R7 fill과 다른 이름·분모를 쓴다. 빈 분모는 null이다. (FR-15, NFR-10)
- R4. MLflow run에 protocol·snapshot manifest·Git revision·환경 패키지·모델/가중치/설정 hash·거리함수·청크·장치·지표·쿼리별 결과를 남긴다.
  Python 앱에는 MLflow를 import하지 않고 별도 스크립트에서 사용한다. 원본오디오는 artifact로 올리지 않는다. (FR-15, NFR-04)
- R5. 033을 legacy import할 때 당시 실행과 오늘의 수집을 구별하고 누락된 API/오디오 hash/청취 검수 근거를 명시한다.
  development 지표로만 기록하며 provenance_complete=false다. 쿼리별 row/video/label snapshot 식별자를 대조해 저장한다.
  이번 CLI는 test 기록 옵션을 제공하지 않고 나중에 완전한 실험으로 소급 승격하지 않는다. (FR-15, NFR-10)
- R6. 감사 보고서·독립 에이전트 근거를 저장하고 기존 문서의119/120 오류와 CLEWS 우선후보/공식 거리/홀드아웃 한계를 정정한다. (FR-15, NFR-10)
- R7. E:의 SQLite와 artifact 경로를 쓰는 로컬 MLflow 설정·시작 명령·복구/백업 절차를 문서화하고 실제 run 조회·artifact 다운로드를 확인한다.
  기존 base/GPU 환경 버전은 보존하며 모델 의존성과 MLflow 설치 버전을 명시한다. DVC는 대용량 버전 관리가 필요해질 때의 선택지로 문서화한다. (FR-15, NFR-01)
- R8. 다음 독립 서비스 평가 프로토콜을 명시한다: 새 영상·검수된 가창/토크/BGM/NONE 라벨, 실제 PANNs SEG 후보,
  고정 catalog·모델·보정 threshold, 공식 CLEWS 거리 대조와 시간/budget 통제 결과를 구별한다.
  미검수 영상은 후보 데이터로만 보존하고 성능 보장이나 최종 테스트 수치로 발표하지 않는다. (FR-14, FR-15, NFR-10)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given tmp 입력 CSV/JSON, When snapshot, Then 내용 복사·SHA·size·역할이 맞고 같은 입력은 같은 snapshot을 재사용하며 원본 변경은 다른 SHA로 남는다 | R1 | unit |
| AC-2 | Given 오디오·.env·root밖 파일·변조된 기존 snapshot, When snapshot, Then 읽기/복사 전에 금지 입력을 거절하고 변조는 무결성 오류다 | R1 | unit |
| AC-3 | Given 영상이 겹치는 split 또는 unreviewed test, When protocol validate, Then 오류이며 정상 disjoint reviewed test는 안정적인 digest를 낸다 | R2 | unit |
| AC-4 | Given SONG 정답 수락1·오답 수락1·정답 거절1·NONE 거절1·NONE 수락1, When 서비스 지표, Then correctAccepted1, incorrectAccepted2, acceptedPrecision1/3, correctSongRecall1/3, noneRejection1/2이고 빈 분모는 null | R3 | unit |
| AC-5 | Given 033 결과/CSV/캐시 근거, When legacy import, Then MLflow의 development 지표·artifact·누락 태그·현재 수집시각과 원래 revision이 조회되며 snapshot SHA가 일치한다 | R4, R5, R7 | 문서/실행 확인 |
| AC-6 | Given 감사 문서, Then119곡 정정과 성공조건부 fill/긴 챕터/거리 차이/검수 한계가 기록되고 독립 서비스 평가 완료를 주장하지 않는다 | R6 | 문서 |
| AC-7 | Given MLflow 로컬 설정, Then E: SQLite/artifact의 run 조회와 artifact 다운로드가 실제로 성공하고 재현·백업 명령 및 고정 버전이 문서에 있다 | R7 | 문서/실행 확인 |
| AC-8 | Given 후속 평가 프로토콜 문서, Then development/calibration/test 역할·라벨 검수·새 영상·실제 SEG·거리별 조건·추가 비교를 사전에 명시한다 | R8 | 문서 |

## 계약

[contract.md](contract.md), [REC 계약](../../docs/contracts/domains/recognition.md).

## 데이터 변경

앱 DB 변경 없음. 작은 검증 프로토콜·감사 문서는 Git, run별 입력 사본·지표·벡터는 E: MLflow artifact에 보관한다.
기존033 결과·벡터와 카탈로그·정답표는 보존한다.

## 범위 밖

- 020 운영 Recognizer 연결, 사용자 화면 변경, 모델 추가학습.
- 없는 API응답·음원 hash·청취 검수 기록을 과거 자료로 복원했다고 주장하는 것.
- 미검수 새 영상을 독립 골드 테스트로 선언하거나 이번 스펙에서 서비스 정확도 목표를 확정하는 것.
- DVC 서버·클라우드 계정·외부 SaaS 전송, 원본 오디오 영구 보관.

## 미결 사항

없음. 새 방송 URL은 사용자의 선택을 받을 수 있으나 이번 도구·프로토콜 구현과 독립이다.
응답이 없으면 공개 챕터 영상 후보를 선정하고 unreviewed로만 기록한다. 최종 서비스 평가는 별도 스펙에서 독립 검수 뒤 수행한다.

## 검증 기록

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
