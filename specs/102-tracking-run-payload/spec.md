---
id: "102"
title: MLflow 분석 Run 기록 내용 v1 (허용 목록·단위·측정 경계·분모·결측·한도)
status: Done           # T1~T7 구현·spec-verify 통과(2026-12-23)
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099", "101"]
---

# 102 MLflow 분석 Run 기록 내용 v1 (Z4-Payload)

> 작성 기준: A 워크트리 `feature/mlflow-service-tracking`, HEAD `71dfd1c`(101 T1~T5 구현·최종 spec-verify `Done`).
> 099 spec.md "후속 연동" **Z4-Payload**(`RunOpening.tags`·`RunRecord`·`RecordMetric` 내용과 허용 목록)를 이 스펙으로 확정한다.
> 정의 출처: 089 contract 3절(Run 스키마 v1 후보)·6절(금지 필드)·9절(구간 집계)·10절(정답 부재),
> D [092 contract](../../../segmentation-evaluation/specs/092-segmentation-evaluation/contract.md) 1~5절(시간 규약·집계 정의·X1-A 지표 이름),
> D [096 contract](../../../segmentation-evaluation/specs/096-segmentation-audit-report/contract.md) 3절(`failed_only_seconds`),
> E [093 contract](../../../song-recognition-integration/specs/093-song-recognition-integration/contract.md) 1~3절(`RecognitionStats`·기록 제안),
> E [095 contract](../../../song-recognition-integration/specs/095-song-recognition-runtime/contract.md) 1·4절(`RuntimeStatus`·`RuntimeReport`·분석 시점 기록 요청),
> E [100 contract](../../../song-recognition-integration/specs/100-recognition-process-isolation/contract.md) 2절(격리 실패가 `skipped.failed`로 드러남).
> D·E 경로는 각 워크트리 기준이며 통합 뒤 `specs/<번호>-*/contract.md`다. 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·공용 문서는 바꾸지 않았다.

## 배경

099·101로 기록을 **담아 두고 보내는 길**(outbox, 전송자, 수명주기)은 생겼지만, 그 길에 **무엇을** 싣는지는 정해지지 않았다.
`RunOpening.tags`는 `dict[str, str]`, `RunRecord`는 `params`·`tags`·`metrics`를 아무 키로나 받는다. 099 3절 검증은 금지 토큰·URL·이메일 모양만 막는
**방어선**이고, 키 허용 목록·단위·분모·결측 규칙은 Z4로 미뤘다(099 contract 3절 끝 문장).

지금 이대로 Z2가 기록기를 켜면 생기는 문제는 다음과 같다.

1. **허용 목록 없음.** 호출자가 임의 키를 만들 수 있어 개인정보가 섞일 여지가 키·값 형식 검사에만 달려 있다.
2. **단위·분모 미정.** 089 3절은 후보 표이고, D는 `seg_*_s`(초)·비율 분모 D, E는 `recognition.*`(분모 `candidates`)을 따로 제안했다. 한 Run 안에서 합쳐진 규칙이 없다.
3. **측정 경계 미정.** `time.download_seconds` 등은 "단계 시작 시각 차"라고만 되어 있고, 어느 커밋 시각인지, 업로드처럼 단계가 없는 경우는 어떻게 하는지 없다.
4. **결측 표현 미정.** MLflow 지표에는 null이 없다. 089·092는 "쉼표 목록 태그"를 제안했지만 태그 값은 250자까지라 D가 없을 때 seg 결측 이름(약 40개)을 다 담지 못한다.
5. **결정성 미정.** 099 `add_terminal`은 정규 JSON이 다르면 `CONFLICT`다. 시작 시 재조정(099 9절 4)이 같은 분석을 다시 기록하려면 같은 사실에서 같은 바이트가 나와야 한다.
6. **교차 브랜치 의존.** D의 `setlister.segmentation.coverage`와 E의 `setlister.recognition.*`은 A 브랜치에 없다(`src/setlister/segmentation/`에 `coverage.py` 없음, `src/setlister/recognition/` 없음).
   A가 지금 import하면 깨진다.

## 범위와 완료 조건

T1~T7로 끝난다. 새 모듈 `src/setlister/tracking/payload.py` 하나, 테스트 도우미 `tests/tracking_payload_fixtures.py`, 새 테스트 2개(`tests/test_tracking_payload.py`, `tests/test_tracking_payload_outbox.py`)만 만든다.
순수 함수(사실 → 기록 내용)와 합성 고정 입력만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.
**앱 어디에서도 이 모듈을 부르지 않는다.** `pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`, 099/094/089/101 모듈, 의존성·락파일·배포 설정·`docs/`·`specs/README.md`는 바꾸지 않는다.

## 사용자 스토리

- 운영자로서 MLflow에서 분석 하나를 열면 **무엇이 측정값이고 무엇이 측정되지 않았는지**를 Run 안에서 바로 구분하고 싶다(결측을 0으로 보지 않도록).
- 운영자로서 가창·대화 시간과 비율이 **어떤 분모**로 계산됐는지 키 이름과 계약만 보고 알고 싶다.
- 운영자로서 실시간 기록과 소급 기록이 **같은 이름·같은 단위**를 쓰고, 소급에서 없는 값은 "그때 기록하지 않음"으로 남길 원한다.
- 사용자로서 내 영상 제목·URL·채널·이메일·메모·내가 입력한 곡명이 MLflow 어디에도 남지 않길 원한다.

## 요구사항

- R1 (NFR-04). 기록 키는 계약의 **허용 목록**(파라미터·태그·지표 각각 고정 집합)에서만 나온다. 허용 목록 밖 키는 만들어지지 않으며, 만들어지면 프로그래밍 오류로 거절한다.
- R2 (NFR-04). 기록 값 중 자유 문자열은 계약이 정한 **형식**(모델 ID, 16진 해시, 열거 값, 예외 클래스 이름)만 받는다. 입력 사실 모델에는 제목·URL·채널·이메일·메모·곡명·아티스트·사용자 id·분석 id를 담을 필드가 없다.
- R3 (FR-15, NFR-10). 모든 지표는 계약 표의 **단위**(초·MiB·개·0~1 비율·배속)와 **분모**를 따른다. 구간 집계(`seg_*`)는 092 정의·이름을 그대로 쓰고 다시 계산하지 않는다.
- R4 (NFR-10). 시간 지표는 계약의 **측정 경계**(어느 사건에서 어느 사건까지)로만 계산한다. 단계가 없는 경우(업로드의 다운로드)와 도달하지 못한 단계(실패)는 결측이다.
- R5 (NFR-10). 허용 목록의 모든 **기록 단위**는 "값" 또는 "결측 태그 하나" 중 정확히 하나로 나타난다(둘 다·둘 다 아님 없음). 결측은 0으로 쓰지 않고 이유 코드를 남긴다.
- R6 (FR-15). 같은 사실 입력은 같은 `RunOpening.tags`·`RunRecord`(정규 JSON 바이트까지)를 만든다. 시계·난수·환경을 읽지 않는다.
- R7 (FR-15). 가장 큰 기록(모든 단위 값 있음 + 병합 전 측정 + 인식 SUGGEST)도 094 `split_batch` **요청 한 개**에 들어가고, 099 3절 검증을 통과해 outbox에 `ADDED`로 들어간다.
- R8 (FR-15, NFR-10). 검증된 정답이 없으므로 정확도 계열은 기록하지 않고 `eval.status=not_evaluable`, `eval.reason=no_verified_labels`를 남긴다. 사용자 수정 수는 이 버전에서 기록하지 않는다(X6-Eval).

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 사실 모델 / When 금지 필드(`title`, `source_url`, `channel_name`, `email`, `note`, `artist`, `user_id`, `source_id`)를 넣어 만들면 / Then `ValidationError`(extra forbid)다. 자유 문자열 필드에 형식 밖 값(`a@b.co`, `https://x`, 공백, 대문자 hex, 251자)을 넣으면 거절한다 | R2 | unit |
| AC-2 | Given 합성 사실 LIVE_FULL / When 파라미터·시작 태그를 만들면 / Then 계약 3절 표의 키·값 문자열과 정확히 같고 `tracksync.schema_version=1`, `run_kind=live`, `git_sha`가 없으면 `unknown`이다. 소급 사실이면 코드 상수 파라미터는 모두 `missing.<키>=not_recorded_at_analysis_time` 태그다 | R1, R4, R5 | unit |
| AC-3 | Given LIVE_FULL·UPLOAD_FAILED·BACKFILL / When 시간·청크·트랙·점수·자원 지표를 만들면 / Then 계약 4절 경계·단위·분모대로 값이 나오고, 업로드 다운로드는 `not_applicable`, 도달하지 못한 단계는 `not_reached`, 분모 0은 `empty_denominator`, 소급은 `not_recorded_at_analysis_time`, 미계측은 `not_measured`, Linux 밖 자원은 `unavailable_on_platform`이다 | R3, R4, R5 | unit |
| AC-4 | Given 092 F1과 같은 구간 집계 사실 / When `seg_*` 지표를 만들면 / Then 092 5절 이름·단위로 값이 나오고(`seg_singing_exclusive_ratio = 22.4/25.4`) 병합 전 측정은 `pre_` 접두사다. D 결측이면 범위 의존 지표 대신 `missing.seg.range=duration_missing` 하나, 분류기 stub이면 seg 단위 전체가 `classifier_stub`, 092 항등식이 1e-6을 넘게 어긋나면 그 측정 시점 단위 전체가 `inconsistent`다 | R3, R5 | unit |
| AC-5 | Given 인식 사실 SUGGEST·OFF·기록 없음 / When `recognition.*`을 만들면 / Then SUGGEST는 093 3절 키·분모(`candidates`)대로, OFF는 집계 단위가 `not_applicable`, 기록 없음은 실시간 `not_measured`·소급 `not_recorded_at_analysis_time`이다. `ranked + Σskipped ≠ candidates`이면 집계 단위가 `inconsistent`다. 정확도 지표는 없고 `eval.status=not_evaluable`이다 | R3, R5, R8 | unit |
| AC-6 | Given 세 합성 사실 / When `build_run_payload`를 두 번 부르면 / Then 결과의 정규 JSON이 같고, 모든 키가 허용 목록 안이며, 모든 기록 단위가 값 또는 결측 태그 중 정확히 하나이고, 결과 어디에도 사실에 넣은 적 없는 문자열(감시 문자열 `PRIVATE-102`, `example.invalid`)이 없다. 허용 목록 밖 키를 섞은 기록은 `PayloadAllowlistError`다 | R1, R5, R6 | unit |
| AC-7 | Given 가장 큰 합성 사실 / When `split_batch`에 넣으면 / Then 요청이 정확히 1개이고 모든 값이 250자 이하다. 임시 디렉터리의 실제 outbox 파일에 `add_terminal`하면 `ADDED`, 같은 사실로 다시 만들어 넣으면 `DUPLICATE`다 | R6, R7 | integration |

## 범위 밖

- 파이프라인·복구에서 사실을 모으고 기록기를 부르는 일(Z2), 단계 시각·청크 시간·자원·복구 횟수 계측(Z2, 공용 `pipeline.py`).
- artifact(요약·설정 JSON, CSV, 히스토그램 JSON, SVG, HTML) 생성과 업로드(Z5). 102의 `RunPayload.missing`은 Z5의 `summary.json.missing` 입력이 된다.
- D `segment_coverage`·`span_statistics`·`loudness_alignment`, 096 `failed_only_seconds` 호출(통합 뒤 Z4-D, 아래 "후속 연동").
- E `RecognitionStats`·`RuntimeReport`를 사실로 바꾸는 일(통합 뒤 Z4-E), `recognition.user_confirmed`, 사용자 수정 연결·검증 정답(X6-Eval, 089 10절).
- 소급 등록 CLI(089 7절). 102 사실 모델의 소급 규칙만 정한다.
- 앱 DB 스키마, `docs/erd.md`·`docs/prd.md`, `specs/README.md` 등록(총괄).

## 결정 기록

- 2026-12-23 설계: **사실 모델 → 순수 빌더** 구조로 한다. `payload.py`는 표준 라이브러리·pydantic·같은 패키지 `outbox`(`RunKind`·`Outcome`·`RunRecord`·`RecordMetric`)·`batch`(테스트만)만 쓴다.
  `setlister.db`·`ingest`·`segmentation`·`recognition`·`api`를 import하지 않는다. ORM → 사실 변환은 Z2(공용 `pipeline.py`)가 한다. 이렇게 하면 D·E 모듈이 A 브랜치에 없어도 컴파일·테스트가 된다.
- 2026-12-23 설계: D 정의 재사용은 **필드 이름이 같은 사실 모델**로 한다. `CoverageFacts`·`LabelSecondsFacts`·`SpanStatsFacts`·`LoudnessFacts`의 필드는 092 `SegmentCoverage`·`LabelSeconds`·`LabelSpanStats`·`LoudnessAlignment`와 이름·의미가 같다.
  통합 뒤 Z4-D는 `CoverageFacts.model_validate(segment_coverage(...).model_dump(mode="json"))` 한 줄로 바꾸며, 102는 그 대조 테스트를 미리 만들지 않는다(없는 모듈을 import하지 않는다). 계산을 다시 구현하지 않는다.
  구현이 하나뿐인 Protocol은 만들지 않는다(CONTRIBUTING 3.1). 사실 모델은 추상화가 아니라 데이터 운반체다.
- 2026-12-23 설계: 라벨 이름은 `SEGMENT_LABELS = ("singing", "humming", "bgm", "talk")`(092 `EXCLUSIVE_PRIORITY` 순서) 리터럴이다. 테스트가 `setlister.db.models.SegmentLabel` 값 집합과 같음을 확인한다(테스트는 `db`를 import해도 된다).
  E의 `RuntimeStatus` 8개 값도 리터럴로 복사한다. E 모듈과의 대조는 통합 뒤 Z4-E다.
- 2026-12-23 설계: **결측은 단위별 태그** `missing.<단위>=<이유>`다. 089·092의 쉼표 목록 태그(`segment_coverage.missing`)는 250자 한도를 넘을 수 있어 쓰지 않는다.
  단위는 계약 2절의 유한 목록이라 태그 수에 상한이 있다(최대 결측 태그 수 = 단위 수). D가 없을 때 범위 의존 seg 지표 약 40개는 단위 `seg.range` 하나로 묶인다.
  `not_applicable`도 결측 태그로 남긴다 — "모든 단위는 값 또는 결측 태그 하나"라는 완전성 검사를 단순하게 유지하기 위해서다.
- 2026-12-23 설계: 089 3절 후보에서 이름을 둘로 쓰던 값은 하나로 줄인다. `segments.<label>.count`(병합 뒤 행 수)는 092 `seg_<label>_count`와 같은 값이라 빼고 092 이름을 쓴다.
  089의 `recognizer` 파라미터는 E 093·095의 `recognition.mode`로 대체한다. 089 `catalog` 파라미터는 인식 모드가 `suggest`일 때만 값이 있다.
- 2026-12-23 설계: 093의 `recognition.user_confirmed`는 v1에 넣지 않는다. 첫 종료 기록이 Run 값이고(099 `CONFLICT`), 사용자 확정은 그 뒤에 생기므로 종료 시점 사실이 아니다. X6-Eval에서 별도 기록 시점과 함께 정한다.
- 2026-12-23 설계: `tracks.*`·`suggestions.*`는 사실을 모은 시각의 값이다. 그 시각을 태그 `tracks.as_of`로 남긴다(089 3절 `as_of`). 실시간은 종료 커밋 시각, 소급은 CLI 실행 시각.
- 2026-12-23 설계: 의미 검사는 **단위별로 낮춘다**. 타입·유한·음수 같은 구조 위반은 사실 모델 생성에서 `ValidationError`(Z2가 잡아 기록을 건너뛴다 — 099 9절 2),
  092 항등식·093 불변식 같은 교차 검사 위반은 그 단위만 `inconsistent` 결측으로 바꾸고 나머지는 기록한다. 한 값의 버그로 Run 전체를 잃지 않기 위해서다.
- 2026-12-23 설계: 101 **G-Z5 관문은 그대로다**. 102가 끝나도 Z2는 Dev에서 종료 기록을 켜지 않는다. 102는 Run 본문만 정하며 artifact 없는 v1 Run 수용 여부는 사용자 결정으로 남는다.
- 2026-12-23 T1 검토: 사실 모델·합성 고정 입력(`56f73f0`)이 AC-1과 `dd9440a` 계약 3절·9절과 같다(형식 4개, `bool` 거절, frozen·extra 금지로 개인정보 키 거절, 구조 검사 8문구, `RUNTIME_STATUSES`, `SEGMENT_LABELS`, `T0`·`f1_measurement()`·세 도우미, import는 `outbox`의 공개 이름뿐). 한 곳이 3절 기본 수 규칙과 다르다: `CoverageFacts.duration_seconds`가 비유한·음수를 받는다 → T2에서 `NonNegativeFloat | None`과 거절 테스트를 함께 넣는다. 문서 정정 없음. 이 조건을 붙여 T2를 시작해도 된다.
- 2026-12-23 T2 검토: 기록 단위·허용 목록·파라미터·태그(`fcf3e27`)가 AC-2와 계약 2·4·8절(뼈대)과 같다(단위 49개·키 철자·수 15/7/58/127, 시작 태그 7개, 종료 고정 태그 7개, 파라미터 결측 우선순위 한 곳). T1 조건(`CoverageFacts.duration_seconds` 유한·`>= 0`)이 해소됐다. 문서 정정 없음. T3을 시작해도 된다.
- 2026-12-23 T3 검토: 시간·청크·트랙·점수·자원 지표(`2155d56`)가 AC-3과 계약 5절의 측정 경계·단위·분모·백분위수와 같다(단계 경계, 시간 검사 4종·같은 시각 통과, `empty_denominator`, `chunks.retries` 항상 결측, 점수 `inconsistent` → `no_values`, `resource` 순서). 한 곳이 2절 결측 우선순위와 다르다: 시간 검사 실패·시작 없음 분기가 실시간 업로드의 `time.download_seconds`(2번 `not_applicable`)와 D 결측의 `time.speed_x`(4번 `duration_missing`)까지 `inconsistent`·`not_measured`로 덮는다 → T4에서 고치고 테스트를 더한다. 문서 정정 없음. 이 조건을 붙여 T4를 시작해도 된다.
- 2026-12-23 T4 검토: 구간 집계 지표(`261f0db`)가 AC-4와 계약 6절과 같다(092 이름 그대로 85키·`pre_` 35키, `exclusive_ratio`만 나눔, 측정 검사 4종·음량 검사·허용 오차 1e-6, stub → 11단위 `classifier_stub`, D 결측 → `missing.seg.range=duration_missing` 하나와 41~44 `duration_missing`, 불일치는 그 측정의 단위만, `SEGMENT_LABELS` = DB `SegmentLabel`). T3 조건(업로드 download `not_applicable`·D 결측 speed `duration_missing` 우선)이 해소됐다. 문서 정정 없음. T5를 시작해도 된다.
- 2026-12-23 T5 검토: 인식 기록과 평가 불가 표시(`68a3584`)가 AC-5와 계약 7절과 같다(SUGGEST 키·분모 `candidates`, OFF counts·window `not_applicable`, 기록 없음 실시간 `not_measured`·소급 `not_recorded_at_analysis_time`, 불변식·`suggestions_saved > ranked × top_k` → counts `inconsistent`, 창 길이 불일치 → window `inconsistent`, runtime 상태 5종 → load·memory `not_applicable`, 정확도 키 없음·`eval.status=not_evaluable`). 문서 정정 없음. T6을 시작해도 된다.
- 2026-12-23 T6 검토(`8447d7a`, 기록은 tasks.md T6): 허용 목록·완전성·결정성 게이트(`948a539`)가 AC-6과 계약 8절과 같다(`check_allowlist` 문구 7개·검사 순서, `build_run_payload` 끝에서 잡지 않고 호출, 키 오름차순, LIVE_FULL 결측 1·BACKFILL 33). 문서 정정 없음. T7을 확인 테스트로 고정했다.
- 2026-12-23 T7 검토: 확인 테스트(`47afbae`)가 AC-7과 같다(LIVE_FULL·가장 큰 변형 모두 `split_batch` 요청 1개·값 ≤ 250자, 가장 큰 변형의 `classifier.model` 199자가 최장, 세 고정 입력이 임시 outbox 파일에서 `ADDED` → `DUPLICATE` → `CONFLICT`이고 첫 종료 기록 유지). 제품 코드 변경 없음, 반례 두 개가 실패함을 재현했다. 문서 정정 없음. T1~T7이 모두 끝나 spec-verify를 시작해도 된다.

## 미결 사항

없음(이 스펙 범위). 아래 "후속 연동"의 관문은 102의 완료 조건이 아니다.
101 G-Z5(artifact 없는 v1 Run 수용 또는 Z5 선행)는 사용자·총괄 결정으로 계속 열려 있다.

## 후속 연동 (이 스펙 밖)

| ID | 102가 남기는 것 | 순서·관문 |
|---|---|---|
| Z4-D | `CoverageFacts`·`SpanStatsFacts`·`LoudnessFacts`(092 필드 이름 그대로), `SegmentFacts.failed_chunk_seconds`·`processed_unclassified_seconds` | D 브랜치(092·096)가 통합 브랜치에 들어온 뒤. 092 F1 → `model_dump` → 사실 모델 대조 테스트 1개, `seg_failed_chunk_s`는 096 `failed_only_seconds` 정의로 계산. 102 사실 이름이 어긋나면 102 계약을 먼저 고친다 |
| Z4-E | `RecognitionFacts`(093 `RecognitionStats`·095 `RuntimeReport` 필드 대응표, 계약 6절) | E 브랜치(093·095·100)가 통합된 뒤. `RuntimeStatus` 값 대조, `skipped` 키 대조 테스트 |
| Z2-Pipeline | `build_opening_tags(context)`, `build_run_payload(facts)` → `RunPayload.record`를 `analysis_finished(..., record=...)`에 | Z4-D·Z4-E 뒤, **G-Z5 뒤**. 단계 시각·청크 시간·복구 횟수·자원 계측(계약 4절 경계), ORM → 사실 변환, 시작 시 재조정에서 같은 사실 재구성(R6) |
| Z5-Artifact | `RunPayload.missing`(이름 → 이유), `RunPayload.record` | 101 G-Z5. `summary.json`의 `missing`·파라미터·지표 원천. 히스토그램 JSON은 092 `score_histogram` |
| Z6-Ops | 결측 태그로 Run별 미계측 항목 확인 | Dev 검증(089 AC-17·18)에서 분석 1 소급 Run의 지표를 DB 읽기 결과와 대조 |
| Backfill | 사실 모델의 `run_kind=backfill` 규칙(계약 3·4절 "소급" 열) | 089 7절 CLI. Z4-D 뒤(구간 집계가 필요). 실제 DB 읽기는 총괄 승인 뒤 |
| X6-Eval | `eval.status`·`eval.reason` 태그 자리 | 수정 연결 메타데이터(089 Q6), 검증 정답 원천. 스키마 버전 `2`로 올린다 |

## 검증 기록

- 2026-12-23 spec-verify (Claude, 단독 검증 슬롯). 커밋 범위 `dd9440a..4a64758`(첫 구현 `56f73f0`의 부모 → T7 검토). 작업 트리 깨끗, 미커밋 변경 없음.
- **실행한 게이트**(`PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·동기화·네트워크 없음):
  `ruff check .` All checks passed · `ruff format --check .` 725 files already formatted · `mypy` no issues in 101 source files ·
  `pytest -m unit --no-cov -v` **1161 passed**(437 deselected) · `pytest -m integration --no-cov -v` **436 passed**(1162 deselected) ·
  `pytest -q` **1590 passed**, 8 deselected(e2e), TOTAL 5867문·1270분기 Miss 0·BrPart 0 **100%**, `src/setlister/tracking/payload.py` 500문·164분기 **100%**.
- **실행하지 않은 것**: e2e(`-m e2e`, 102 공통 규칙상 제외 — 102는 서버·포트·네트워크를 쓰지 않는 순수 모듈), 실제 MLflow, Dev, 실제 DB·`data/`·`.env`. UI 도메인 없음(화면 확인 해당 없음).
- **AC 대조**(모두 위 실행 출력에서 이름으로 PASSED 확인, tasks.md 테스트 이름 누락 없음)

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `test_facts_reject_private_fields`, `test_facts_reject_free_text_outside_formats`, `test_facts_reject_structural_violations`, `test_fixture_facts_are_valid`, `test_payload_module_imports_only_allowed_modules` | 통과(unit) |
| AC-2 | `test_record_units_match_the_contract`, `test_opening_tags_match_the_contract`, `test_params_follow_run_kind_and_recognition_mode`, `test_fixed_terminal_tags` | 통과(unit) |
| AC-3 | `test_time_metrics_follow_stage_boundaries`, `test_time_metrics_reject_out_of_order_stages`, `test_count_and_score_metrics`, `test_resource_loudness_and_retry_missing_reasons` | 통과(unit) |
| AC-4 | `test_seg_metrics_copy_the_092_f1_facts`, `test_seg_duration_missing_collapses_range_metrics`, `test_seg_classifier_stub_marks_every_seg_unit`, `test_seg_inconsistent_measurement_marks_only_its_units`, `test_segment_labels_match_the_db_enum` | 통과(unit) |
| AC-5 | `test_recognition_suggest_metrics`, `test_recognition_off_and_absent`, `test_recognition_inconsistent_counts`, `test_runtime_status_controls_load_metrics`, `test_no_accuracy_metrics_without_verified_labels` | 통과(unit) |
| AC-6 | `test_payload_is_complete_and_deterministic`, `test_check_allowlist_rejects_records_outside_v1`, `test_payload_never_echoes_private_sentinels` | 통과(unit) |
| AC-7 | `test_largest_payload_fits_one_batch[live_full]`·`[largest]`, `test_payload_enters_the_outbox_once` | 통과(integration, 임시 파일 outbox) |

- **계약 대조**(정적 + 탐침): 범위는 102 파일 4개와 스펙 문서뿐이고 앱 어디에서도 `setlister.tracking.payload`를 부르지 않는다. `payload.py`의 `setlister.*` import는 `setlister.tracking.outbox`의 `Outcome`·`RecordMetric`·`RunKind`·`RunRecord`뿐(표준 라이브러리는 1절 목록 밖 `itertools.pairwise`·`statistics.fmean`을 더 쓴다 — 표준 라이브러리이므로 수용). `Any`·`# type: ignore`·시계·난수·환경·파일 읽기 없음.
  형식 4개·구조 검사 8문구·`RUNTIME_STATUSES`, 단위 49개·키 수 15/7/58/127, 결측 결정 순서, 측정 경계, 092 이름, 인식 분모, `check_allowlist` 문구 7개·순서가 1~9절과 같다.
  탐침(스크래치, 커밋 안 함)으로 세 고정 입력의 (파라미터·종료 태그·지표·결측) = LIVE_FULL (15·10·126·1), UPLOAD_FAILED (10·37·24·30), BACKFILL (1·40·65·33), 모든 지표 값 `float`, 두 번 빌드한 `model_dump_json()` 같음을 확인했다.
- **한도(R7) — 실행 사례와 분석 상한 구분**: 실행으로 확인한 것은 LIVE_FULL과 가장 큰 값 변형(`classifier.model` 199자, 지표 126)의 `split_batch` 요청 1개, 그리고 고정 입력 중 태그가 가장 많은 BACKFILL 40개다. 종료 태그 최대 58 + `tracksync.outcome` 1 = 59(파라미터 15, 지표 127, 합 ≤ 201)는 **분석 상한**이며 그 조합 자체를 `split_batch`로 실행하지는 않았다. 094 한도(파라미터·태그 100, 지표·합 1000, 1 MB) 안이다.
- **durable outbox 증거**: 임시 SQLite 파일 하나에 세 고정 입력이 `ADDED` → 새로 만든 같은 사실 `DUPLICATE` → `suggestions_total + 1` 변형 `CONFLICT`, terminal 이벤트는 첫 기록 하나만 남는다. 실제 MLflow 전송은 하지 않았다(099·101 범위).
- **남는 한계·후속**: 101 **G-Z5 관문은 열리지 않았다** — 102 Done이어도 Z2는 Dev에서 종료 기록을 켜지 않는다. Z4-D(092 `segment_coverage`·096 `failed_only_seconds` 대조, F1 span 손계산값 대조), Z4-E(`RuntimeStatus`·`SkipReason` 대조), Z2-Pipeline(계측·ORM → 사실·재조정), Z5-Artifact, Backfill CLI, X6-Eval은 통합 뒤 "후속 연동" 표대로다. `specs/README.md`는 총괄 담당이라 이 검증에서 바꾸지 않았다.
