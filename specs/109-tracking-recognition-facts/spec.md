---
id: "109"
title: 인식 사실 어댑터 (093·095 → 102 RecognitionFacts·RuntimeFacts)
status: Done           # 2026-12-23 검증. 기록 활성화·Z2는 범위 밖
milestone: Post-MVP
domains: [REC, ING]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "093", "095", "100", "102", "108"]
---

# 109 인식 사실 어댑터 (Z4-E)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `000b150`(A+D `ae05d9f` 위에 E `4999991` 병합: 093·095·100이 102·108 위에 들어옴).
> 102 contract 10절 "후속 인터페이스" **Z4-E**(`RecognitionStats.skipped`의 `SkipReason` 키 → 문자열, `RuntimeReport` → `RuntimeFacts`, `RuntimeStatus` 값 집합 = `RUNTIME_STATUSES` 대조)를 이 스펙으로 확정한다.
> 정의 출처: 089 contract 4절(`catalog`)·Q8(`recognition.mode`), 093 contract 2·3절(`RecognitionStats`, 불변식, 기록 제안), 095 contract 1·4절(`RuntimeReport`, 상태 표, 기록 요청),
> 100 contract 2절(격리 실패의 `failure` 클래스 이름, 경로별 결과), 102 contract 3·6·10절(사실 모델·결측 규칙·Z4-E). 108의 배치·검증 방식(어댑터는 `setlister.pipeline`, 102는 그대로)을 따른다.
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·선행 스펙 문서는 바꾸지 않았다.

## 배경

102는 인식 결과를 **E 타입을 import하지 않는 사실 모델**(`RecognitionFacts`·`RuntimeFacts`·`RUNTIME_STATUSES`)로 받고, 실제 E 타입과의 대조는 E 통합 뒤 Z4-E로 미뤘다.
E 병합(`000b150`)으로 093 `RecognitionStats`·`SkipReason`·`RecognitionMode`와 095 `RuntimeReport`·`RuntimeStatus`가 같은 브랜치에 들어왔다.

### 병합 검토 (2026-12-23, 읽기 전용)

- 병합 `000b150`의 부모는 `ae05d9f`(A+D, 108 Done)·`4999991`(E, 100 Done), 공통 조상 `9d066fb`.
- `git show --remerge-diff`의 충돌은 `tests/test_architecture.py` `DOMAIN_PACKAGES` 한 곳이다. 해결 결과는 `recognition`·`segmentation`·`tracking`을 모두 남긴 합집합이고, 093 spec "범위 밖" 8번(두 항목을 모두 유지)과 같다.
- `git diff 4999991 000b150 -- src/setlister/recognition scripts tests/test_recognition_* …093·095·100 specs`는 비어 있다(E 쪽 그대로).
  `git diff ae05d9f 000b150 -- src/setlister/{tracking,pipeline,segmentation} tests/tracking_* tests/test_tracking* tests/test_segment*`도 비어 있다(A+D 쪽 그대로).
  `ae05d9f..000b150`의 변경은 E 23개 파일과 `DOMAIN_PACKAGES`의 `"recognition",` 한 줄뿐이다.
- 아키텍처 검사: `tests/test_architecture.py` 12 passed(`--no-cov`). `test_every_domain_package_is_covered_by_the_layering_guards`가 `recognition`을 포함한 11개 패키지로 통과한다.
  `setlister.recognition`은 `catalog`·`db`·`tracklist`·자기 자신만 import하고 `tracking`·`pipeline`·`api`를 import하지 않는다. `setlister.tracking`은 `recognition`·`pipeline`·`ingest`·`db`·`segmentation`을 import하지 않는다(grep).
- 전체 게이트(ruff·mypy·pytest 100%)는 이 설계 작업의 금지 조건(무거운 테스트)에 따라 다시 돌리지 않았다. T1 착수 전 총괄 게이트 결과를 기준으로 삼는다.

### 실제 타입 대조 (읽기 전용 probe, 제품 미수정, 합성 값만)

1. **값 집합은 맞는다.** `tuple(s.value for s in RuntimeStatus) == RUNTIME_STATUSES`(여덟 값·순서까지), `RuntimeFacts.status`의 `Literal` 인자도 같다.
   `{s.value for s in SkipReason} == {"no_window", "empty", "failed"}`, `RecognitionMode` 값 `off`·`suggest` = `RecognitionFacts.mode`의 `Literal`.
2. **OFF는 그대로 넣으면 거절된다.** 093 `recognize_candidates`의 OFF 결과는 `top_k=policy.top_k`(기본 3)·`ranked=0`·`skipped={}`·`suggestions_saved=0`·`window_seconds=None`을 담는다.
   102는 `mode=off`면 `model`·`top_k`·`catalog_sha256`·`ranked`·`skipped`·`suggestions_saved`·`window_seconds`가 모두 None이어야 한다(`recognition off must not carry suggest results`).
   `RecognitionFacts.model_validate(stats.model_dump(mode="json"))`은 OFF에서 `ValidationError`다. 093 contract 3절도 OFF의 집계는 "기록 안 함(0으로 쓰지 않음)"이다.
3. **`RuntimeReport`는 그대로 넣으면 거절된다.** `RuntimeReport.model`이 `RuntimeFacts`에 없어 `extra_forbidden`이다. 모델 ID는 102에서 `RecognitionFacts.model`(093 `RecognitionStats.model`) 하나로만 남는다.
4. **SUGGEST는 모양이 맞는다.** `skipped`는 `dict.fromkeys(SkipReason, 0)`에서 시작해 세 키가 항상 있고, `model_dump(mode="json")`이 `SkipReason` 키를 문자열로, `window_seconds` 목록을 102 튜플로 옮긴다.
   LIVE_FULL과 같은 값의 `RecognitionStats`·`RuntimeReport`를 옮긴 사실을 `live_full_facts()`에 넣으면 `recognition.*`·`catalog` 파라미터·지표·태그·`missing`이 원래 LIVE_FULL과 정확히 같다.
5. **카탈로그 해시는 E 타입에 없다.** 102 `RecognitionFacts.catalog_sha256`(089 `catalog` = 번들 manifest SHA)은 `RecognitionStats`·`RuntimeReport` 어느 쪽에도 없고, 번들 해시는 `scripts/recognition_bundle.py`에만 있다.
6. **가림(redaction)은 102 패턴이 막는다.** `failure`는 095·100 규칙대로 `type(error).__name__`뿐이고 102 `ExceptionName`(`^[A-Z][A-Za-z0-9_]{0,63}$`)이 `"ValueError: C:/secret/path"`·`"valueError"`·`"_Private"`·비ASCII를 거절한다.
   모델 ID는 102 `ModelId`가 경로 모양(`C:/bundle@x`)·대문자를 거절하고 `clews_raw@045`는 받는다. `RecognitionStats`·`RuntimeReport`에는 곡 제목·카탈로그 내용·경로·예외 메시지·사용권 값이 없다(사용권은 `RuntimeConfig`에만 있다).

## 범위와 완료 조건

T1~T3으로 끝난다. 바꾸는 제품 파일은 새 모듈 `src/setlister/pipeline/recognition_facts.py`(어댑터) 하나다.
테스트는 새 파일 `tests/recognition_facts_fixtures.py`(도우미)·`tests/test_recognition_facts.py`·`tests/test_recognition_facts_payload.py`(모두 unit)다.
합성 `RecognitionStats`·`RuntimeReport`만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.

바꾸지 않는 것: 093·095·100 `src/setlister/recognition/*`, 102 `src/setlister/tracking/*`(사실 모델·빌더·결측 규칙), 108 `pipeline/segment_facts.py`·`segment_audit.py`,
앱 파일(`ingest/pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`), `scripts/*`, 기존 테스트·도우미(`tests/tracking_payload_fixtures.py`는 import만),
`tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/README.md`.

**109는 기록을 켜지 않는다.** 어댑터를 부르는 곳(Z2-Pipeline)이 없고, 101 G-Z5도 그대로다. 런타임 생성·`prepare()`·`recognize_candidates` 호출·인식 활성화도 하지 않는다.

## 사용자 스토리

- 운영자로서 MLflow Run의 인식 지표가 실제 093 집계·095 런타임 보고서와 **같은 값**이길 원한다. 별도 계산이나 추정이 끼면 안 된다.
- 운영자로서 인식이 OFF였던 분석은 "0건 인식"이 아니라 **해당 없음**으로 보이길 원한다(093 3절).
- 운영자로서 Run 기록에 곡 제목·카탈로그 내용·파일 경로·예외 메시지·사용권 설정이 새어 나가지 않길 원한다.

## 요구사항

- R1 (Z4-E). `RuntimeReport` → `RuntimeFacts`: `status`는 `RuntimeStatus` 값 문자열, `load_seconds`·`memory_bytes_after_load`·`failure`는 그대로, `model`은 버린다. 값을 고치거나 채우지 않는다.
- R2 (Z4-E, 093 3절). `RecognitionStats`의 `mode`가 OFF면 `RecognitionFacts(mode="off", candidates=…, runtime=…)`만 만든다. OFF 집계(`top_k`·`ranked`·`skipped`·`suggestions_saved`·`window_seconds`)와 호출자가 준 `catalog_sha256`은 버린다.
- R3 (Z4-E). SUGGEST면 `model_dump(mode="json")` → 102 모델로 옮긴다. `SkipReason` 키는 값 문자열, `window_seconds`는 튜플. 빠진 `SkipReason` 키를 0으로 채우지 않고, 093 불변식을 다시 계산·보정하지 않는다(교차 검사는 102 빌더의 `inconsistent`).
- R4 (089 4절, 102 3절). `catalog_sha256`은 호출자가 키워드로 준다(기본 None). SUGGEST에서 None이면 102가 `catalog`를 `not_measured`로 둔다. 값의 출처(번들 manifest SHA를 어디서 읽을지)는 Z2가 정한다.
- R5 (NFR-04). 102 구조 위반(모델 ID·예외 이름 패턴, 음수·비유한, 빠진 키, OFF가 아닌데 결과 없음)은 어댑터가 잡지 않고 `ValidationError`로 낸다. Z2가 잡아 그 Run 기록을 건너뛴다(102 결정 기록, 108과 같음).
- R6 (NFR-10, 가림). 어댑터는 `RecognitionStats`·`RuntimeReport`·`catalog_sha256`만 받는다. `RuntimeConfig`(번들 경로·사용권)·`RankedSong`(곡·점수)·`Path`·예외 객체·문자열 메시지를 받지 않고, 로그를 남기지 않는다.
- R7 (의존 방향). `setlister.pipeline.recognition_facts` → `setlister.recognition.candidates`·`setlister.recognition.runtime`·`setlister.tracking.payload`만.
  `setlister.tracking`은 `setlister.recognition`·`setlister.pipeline`을, `setlister.recognition`은 `setlister.tracking`·`setlister.pipeline`을 import하지 않는다.

## 수용 기준

- AC-1 (R7, Z4-E 대조). `RuntimeStatus` 여덟 값이 순서까지 `RUNTIME_STATUSES`·`RuntimeFacts.status` `Literal`과 같고, `SkipReason` 값 집합이 `RecognitionFacts.skipped` 키 `Literal`과, `RecognitionMode` 값이 `RecognitionFacts.mode` `Literal`과 같다.
  `recognition_facts.py`의 import가 계약 1절 목록과 같고 R7의 역의존이 0건이다(`ast`).
- AC-2 (R1). 여덟 상태 각각의 095 모양 `RuntimeReport`(계약 4.1절 표)가 `runtime_facts`로 `status` 문자열·나머지 세 값 그대로 옮겨지고, 결과 필드 집합에 `model`이 없다.
- AC-3 (R2, R3, R4). OFF 통계(`top_k=3`·`ranked=0`·`skipped={}`·`suggestions_saved=0`·`window_seconds=None`)와 `catalog_sha256="cd"*32`를 주면 결과가 `RecognitionFacts(mode="off", candidates=n, runtime=…)`와 같다.
  SUGGEST 통계는 `skipped` 키가 `str`이고(`SkipReason` 아님) `window_seconds`가 튜플이며, `catalog_sha256`·`runtime`이 들어간다. `runtime=None`이면 `runtime is None`.
- AC-4 (R5, R6). 계약 4.3절의 거절 입력이 모두 `ValidationError`다(예외 메시지·경로 모양 `failure`, 경로 모양·대문자 모델 ID, 빠진 `SkipReason` 키, 음수·`nan` 창 시간, `nan` 로드 시간, 64자리가 아닌 카탈로그 해시).
  어댑터 시그니처의 매개변수가 정확히 `stats`·`runtime`·`catalog_sha256`이다.
- AC-5 (확인). LIVE_FULL과 같은 값의 SUGGEST 통계·`ready` 보고서·`"cd"*32`를 옮긴 사실이 102 `build_run_payload`에서 원래 LIVE_FULL과 `recognition.*` 지표·`recognition.*`·`catalog` 파라미터·`recognition.*` 태그·`missing`이 정확히 같다.
  OFF × 여덟 상태, 창 호출 0건 SUGGEST, 진행 중 트립(`timed_out`) SUGGEST, 카탈로그 없음 SUGGEST, 런타임 없음이 계약 4.4절 표의 결측·태그를 만든다.

## 범위 밖

- Z2-Pipeline: `ingest/pipeline.py` `finalize_source`에서 `runtime.prepare()`·`recognize_candidates`·`runtime.report()`를 부르고 어댑터로 `AnalysisFacts.recognition`을 채우는 일, 카탈로그 해시 출처, 종료 기록, 재조정.
- 인식 활성화·앱 수명주기·격리 구성(095·100 4절, 총괄), 실측(관문 2번), 모델·카탈로그·사용권 결정, Backfill CLI(소급은 102 규칙상 `recognition=None`), Dev·실제 DB·MLflow.
- 102 결측 의미 변경. 아래 "관찰"의 `load_failed` 메모리 결측 이유는 102 그대로 둔다.

## 결정 기록

- 2026-12-23 설계(Claude, 이 스펙): 어댑터 위치는 108과 같은 `setlister.pipeline`(D2와 같은 이유: `tracking`은 생산자 패키지를 import하지 않고, `recognition`은 A의 기록 모델을 알 필요가 없다).
  OFF는 093 3절 "기록 안 함"에 맞춰 버리고, SUGGEST는 `model_dump(mode="json")` → `model_validate`(108 R1과 같은 방식, 정규화 없음). 102·093·095·100 문서와 코드는 바꾸지 않는다.
- 2026-12-23 설계: `catalog_sha256`은 어댑터 키워드 인자다. E 타입에 없는 값을 어댑터가 만들거나 `scripts/`를 import하지 않는다. 출처 결정은 Z2로 넘긴다(아래 후속).
- 2026-12-23 설계: 어댑터는 SUGGEST 통계와 런타임 상태의 조합(예: SUGGEST인데 `ready`·`timed_out`이 아님)을 검사하지 않는다. 102에 그런 규칙이 없고, 새 의미를 만들지 않는다.

## 관찰 (바꾸지 않음, 총괄 참고)

- O1. **Z2 import 경계.** `tests/test_architecture.py::test_api_ingest_and_db_do_not_import_the_classifier_or_eval_modules`가 `ingest`의 `setlister.pipeline` import를 막는다.
  095·100 4절은 Z2 호출 위치를 `ingest/pipeline.py` `finalize_source`로 적었으므로, 108·109 어댑터를 그 파일에서 바로 부를 수 없다. 109 설계를 막지는 않지만 Z2 설계 전에 총괄 결정이 필요하다.
  선택지: (a) 어댑터 두 모듈만 아키텍처 규칙의 예외로 등록(두 모듈은 numpy·librosa를 import하지 않음 — `segment_facts`는 `segment_audit`의 `argparse`·`sqlite3`까지 끌어온다),
  (b) Z2 기록 조립을 `ingest` 밖 상위 모듈(예: 앱 수명주기 쪽)에 두고 `ingest`는 사실 원재료만 넘김, (c) 어댑터를 새 비-heavy 패키지로 옮김(108 재배치 포함, 범위 큼).
- O2. **카탈로그 해시 출처.** 089 4절은 "번들 manifest SHA"인데 src에는 그 값을 주는 타입이 없다(`scripts/recognition_bundle.py`의 고정 해시). Z2가 출처를 정하기 전에는 SUGGEST Run의 `catalog`가 `not_measured`다.
- O3. **`load_failed`의 메모리 결측 이유.** 095는 `ready`가 아니면 `memory_bytes_after_load`를 None으로 두므로 `load_failed`는 항상 `recognition.memory_mib_after_load` `not_measured`가 된다(102 `_runtime_tags`). "해당 없음"에 더 가깝지만 102 의미를 바꾸는 일이라 이 스펙에서 손대지 않는다.
- O4. **100 경로별 결과.** 자식 사망·규약 위반은 상태가 `ready`로 남고 `skipped.failed`로만 드러난다(100 2절). 어댑터는 그대로 옮기며 102 `recognition.failure`는 `none`이다.

## 미결 사항

없음(109 범위). O1·O2는 Z2 착수 전 총괄 결정이며 T1~T3을 막지 않는다. T1부터 순서대로 시작한다.

## 검증 기록

- 2026-12-23, Claude spec-verify(총괄 배정 단독 계산 슬롯). 커밋 범위 `556613d..7b2cdb3`(구현 `1c8229f`·`5f9eb3d`·`f06a79c`, 설계 `6129ce0`·`556613d`는 `000b150` 위).
  환경: `.venv/Scripts`를 PATH 앞에, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`. 설치·네트워크·`.env`·실제 데이터·Dev·포트·E2E 없음, 합성 입력만.
- 백엔드 공통 VERIFY(원문): `ruff check .` All checks passed!, `ruff format --check .` 793 files already formatted, `mypy` Success: no issues found in 112 source files,
  `pytest -q` **2230 passed, 13 deselected**(`-m 'not e2e'`), 8 warnings(서드파티 httpx 사용 중단 경고·기존 `test_chroma` 경고, 109 무관), TOTAL 7323문·1644분기 **100%**, `recognition_facts.py` 11문·2분기 100%.
  e2e는 배정 조건(E2E 금지)에 따라 돌리지 않았다. 109는 API·UI·DB를 건드리지 않고 기록을 켜지 않으므로 e2e 대상 경로가 없다.
- 수용 기준(같은 실행의 junit 결과, 이름으로 대조):

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `test_recognition_facts.py::test_e_value_sets_match_the_102_literals`, `::test_adapter_imports_and_dependency_direction`(2) | 3 passed |
| AC-2 | `test_recognition_facts.py::test_runtime_report_becomes_runtime_facts_without_the_model`(여덟 상태) | 8 passed |
| AC-3 | `::test_off_stats_keep_only_candidates_and_runtime`, `::test_suggest_stats_carry_string_skip_keys_and_tuple_windows`, `::test_off_drops_an_invalid_catalog_hash` | 3 passed |
| AC-4 | `::test_structural_violations_raise_validation_error`(열두 줄), `::test_adapter_signatures_accept_no_paths_config_or_messages` | 13 passed |
| AC-5 | `test_recognition_facts_payload.py::test_adapter_facts_reproduce_the_live_full_recognition_record`, `::test_adapter_facts_produce_the_102_missing_and_tags`(14) | 15 passed |

  109 테스트 41개 모두 통과, 실패·누락 0.
- 계약 대조: `src/setlister/pipeline/recognition_facts.py`는 contract 2·3절 본문·시그니처·docstring과 같고 import는 1절 세 모듈뿐이다.
  `src/setlister/tracking/**`의 `setlister.recognition`·`setlister.pipeline` import, `src/setlister/recognition/**`의 `setlister.tracking`·`setlister.pipeline` import는 0건(grep, AC-1 `ast` 테스트와 같음).
  `000b150..HEAD`에서 `recognition/`·`tracking/`·`ingest/`·`api/`·`db/`·`scripts/`·`docs/`·`test_architecture.py`·`conftest.py`·`tracking_payload_fixtures.py`·`pyproject.toml`·`uv.lock`·`specs/README.md` 무변경.
  구현 diff 추가 줄에 `Any`·`# type: ignore`·`model_construct`·`logging`·`sleep` 없음, 새 Protocol·pydantic 모델 없음.
- 선행 호환: 같은 실행에서 093·095·100 `test_recognition_*` 111 passed, 102 `test_tracking_*` 697 passed, 108 `test_segment_facts*` 84 passed, `test_architecture.py` 13 passed. 102 `live_full_facts()` 재현이 원래 LIVE_FULL과 `==`(AC-5).
- 미활성 확인: `recognition_facts`·`runtime_facts`를 부르는 제품 코드는 어댑터 모듈 밖에 0건(grep). 기록은 켜지 않았고 101 G-Z5는 닫힌 채다. Z2·O1·O2는 "후속 연동"·"관찰" 그대로 총괄 결정으로 남는다.
- 화면: UI 도메인 없음, 브라우저 확인 대상 아님.
- `specs/README.md` 현황 갱신은 배정 조건(공유 문서 금지)에 따라 하지 않았다. 통합 시 총괄이 109를 Done으로 올린다.

## 후속 연동 (이 스펙 밖)

| ID | 109가 남기는 것 | 순서·관문 |
|---|---|---|
| Z2-Pipeline | `recognition_facts(stats, runtime.report(), catalog_sha256=…)` → `AnalysisFacts.recognition`. 인식 단계에 이르지 못한 분석은 `recognition=None` | **O1·O2 결정 뒤**, **101 G-Z5 뒤**. 예외는 넓게 잡아 기록만 건너뛴다(102 10절) |
| Backfill | 사용 안 함(102 BACKFILL은 `recognition=None`) | 089 7절 CLI |
| 090 | `recognition.mode`·`recognition.runtime_status` 태그 | 095 4절 "분석 시점 기록" |
