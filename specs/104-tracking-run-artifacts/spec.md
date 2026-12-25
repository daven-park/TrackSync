---
id: "104"
title: MLflow 분석 Run artifact 오프라인 생성 v1 (요약·설정 JSON·표·음량·그래프·리포트, 결정적·개인정보 차단)
status: Done           # 2026-12-23 spec-verify 통과(T1~T7). G-Z5는 닫혀 있음(스풀·업로드 후속)
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099", "101", "102"]
---

# 104 MLflow 분석 Run artifact 오프라인 생성 v1 (Z5-Gen)

> 작성 기준: A 워크트리 `feature/mlflow-service-tracking`, HEAD `fbc193b`(102 T1~T7 구현·spec-verify `Done`).
> 099 spec.md "후속 연동" **Z5-Artifact** 중 **생성(오프라인) 부분**만 이 스펙으로 확정한다. 업로드(`ArtifactUpload` 구현)는 094 **Y1**(artifact 프록시 경로)을
> 로컬 MLflow로 확인하기 전에는 만들지 않는다(094 contract 7절).
> 정의 출처: 핸드오프 A절(요약·설정 JSON, 구간·트랙 CSV, 음량, 가창 점수 히스토그램, 파형, 분류 타임라인, 분포 그래프, HTML 리포트, 원본·URL·이메일·인증 정보·메모 제외),
> D절(가창 점수·노래 시간 비율·곡명 정확도 구분), E절(정답 없는 정확도는 평가 불가),
> 089 contract 6절(artifact 경로·열 이름·금지 필드)·9절(092 `score_histogram`)·10절(`prediction_key`), 094 contract 7절(Y1 미확인), 099 contract 5·8절(`ArtifactUpload` 자리·재전송),
> 101 contract 7절 **G-Z5**, 102 contract 1~10절(사실 모델·`RunPayload`·결측 이유),
> D [092 contract](../../../segmentation-evaluation/specs/092-segmentation-evaluation/contract.md) 3절(`SCORE_BIN_EDGES`·`ScoreHistogram`)·4절(F1),
> [082 contract](../../../waveform-visualization/specs/082-segment-waveform/contract.md)(1초 음량 `source_loudness`, 오디오 삭제 **전** 저장).
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·공용 문서는 바꾸지 않았다.

## 배경

102로 Run **본문**(파라미터·태그·지표·결측)은 정해졌지만, 089 6절의 artifact(요약·설정 JSON, CSV, 음량, 히스토그램, SVG, HTML)는 아직 없다.
101은 `upload_artifacts=None`으로 열어 두었고, **G-Z5**가 닫혀 있어 Z2는 Dev에서 종료 기록을 켜지 않는다.

Z5는 두 부분으로 나뉜다.

1. **생성** — 사실 → artifact 바이트. 순수 함수라 네트워크·MLflow 없이 지금 만들고 검증할 수 있다. **이 스펙.**
2. **보관·업로드** — 종료 시점 입력을 재시도 동안 지키고(스풀), MLflow artifact 프록시로 PUT. 094 7절이 경로·헤더·응답을 확인하지 못했으므로 **Y1 로컬 확인 뒤**다.

생성을 먼저 확정하는 이유는 다음과 같다.

- **재시도 복구의 바탕**이다. 오디오는 종료 직후 지워지고(089 배경, `finalize_source` → 삭제), 사용자는 그 뒤 트랙을 고칠 수 있다.
  artifact가 "종료 시점 사실 스냅샷 → 결정적 생성"이면, 전송이 며칠 밀려도 스냅샷만 남아 있으면 **같은 바이트**를 다시 만들 수 있다(오디오·현재 DB 불필요).
- **요약과 Run 값의 일치**. 099는 첫 종료 기록을 Run 값으로 고정한다(`CONFLICT`). `summary.json`이 같은 사실에서 `build_run_payload`로 만들어지면 Run 지표와 글자 그대로 같다.
- **개인정보 경계**. 102 사실 모델에는 제목·URL·채널·메모·곡명이 담길 자리가 없다. artifact 입력 행 모델도 같은 원칙으로 만들고, 출력 바이트를 한 번 더 검사한다.

## 범위와 완료 조건

T1~T7로 끝난다. 새 모듈 `src/setlister/tracking/artifacts.py` 하나, 테스트 도우미 `tests/tracking_artifact_fixtures.py`, 새 테스트 `tests/test_tracking_artifacts.py` 하나만 만든다.
합성 사실만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.
**앱 어디에서도 이 모듈을 부르지 않는다.** 업로드·스풀·HTTP·MLflow·파일 쓰기는 없다. `pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`,
089·094·099·101·102 모듈(`payload.py` 포함)과 그 테스트·도우미, `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·배포 설정·`docs/`·`specs/README.md`는 바꾸지 않는다.

**104가 끝나도 101 G-Z5는 열리지 않는다.** G-Z5는 업로더(Z5-Upload)가 스풀(Z5-Spool)과 함께 로컬 MLflow에서 확인되거나, 사용자가 "artifact 없는 v1 Run"을 수용해야 열린다.

## 사용자 스토리

- 운영자로서 MLflow Run을 열면 `report.html` 한 장에서 설정·처리 시간·분류별 시간·결측을 그래프와 함께 보고 싶다(외부 스크립트·폰트 없이).
- 운영자로서 `summary.json`의 숫자가 Run 지표와 **글자 그대로** 같길 원한다(다른 반올림·다른 분모 없음).
- 평가자로서 `tracks.csv`의 `prediction_key`로 예측 행을 고정하고, 가창 **분류 점수** 분포를 정확도와 섞지 않고 보고 싶다.
- 사용자로서 내 영상 제목·URL·채널·이메일·메모·내가 입력한 곡명·아티스트가 artifact 어디에도 남지 않길 원한다.
- 운영자로서 MLflow가 오래 내려가 있다가 살아나도, 오디오가 이미 지워졌어도, 사용자가 그 사이 트랙을 고쳤어도 **종료 시점의** artifact가 올라가길 원한다(스풀·업로드는 후속, 104는 그 바탕인 결정적 재생성).

## 요구사항

- R1 (NFR-04). artifact 입력 모델(행·음량·히스토그램)은 제목·URL·채널·썸네일·이메일·메모·곡명·아티스트·사용자 id·분석(source) id를 담을 필드가 없고, 자유 문자열은 102 형식(`ModelId`)과 열거 값만 받는다.
- R2 (NFR-04). 생성된 모든 파일은 ASCII이고, 계약의 **출력 검사**(URL·이메일 모양·스크립트·외부 참조·CSV 수식 시작 문자 금지)를 통과한다. 위반은 프로그래밍 오류로 거절한다.
- R3 (FR-15). `summary.json`의 파라미터·태그·지표·결측은 같은 사실로 만든 102 `RunPayload`와 **값이 정확히 같다**(JSON 왕복 뒤 `==`). `config.json`은 15개 파라미터 단위 모두에 값·출처·결측 이유를 남긴다.
- R4 (FR-15, NFR-10). 표(`segments.csv`·`tracks.csv`)·음량·히스토그램·그래프는 계약의 열·단위·정렬·숫자 형식을 따른다. 가창 점수는 "가창 분류 점수"로 표기하며 확률·정확도·노래 시간 비율이 아니다. 히스토그램은 092 `ScoreHistogram` 이름·칸 경계 그대로이며 다시 계산하지 않는다.
- R5 (NFR-10). 계약의 **artifact 부분** 8개는 각각 "데이터" 또는 "결측 이유 하나" 중 정확히 하나다. 결측 이유는 102 `MissingReason` 값이며, 대응하는 Run 단위가 있으면 그 단위의 이유를 그대로 쓴다. 사실끼리 어긋나면 데이터를 내지 않고 `inconsistent`다. 0·빈 그래프로 결측을 숨기지 않는다.
- R6 (FR-15). 같은 사실은 같은 바이트(모든 파일, `manifest.json`의 SHA-256까지)를 만든다. 입력 행의 순서와 무관하다. 시계·난수·환경·파일·네트워크를 읽지 않는다. 사실을 JSON으로 저장했다 다시 읽어도 같은 바이트다(재시도 복구의 바탕, 오디오·현재 DB 불필요).
- R7 (FR-15). 입력 행 수에 상한이 있어(구간 20,000·트랙 5,000·음량 86,400) 묶음 크기가 유한하다. 파형은 최대 2,000열이다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given artifact 입력 모델 / When 금지 필드(`title`, `artist`, `note`, `source_url`, `channel_name`, `thumbnail_url`, `email`, `user_id`, `source_id`)를 넣거나 형식 밖 값(분석 키 대문자·31자, 모델 `a@b.co`, 음량 101·`-1`·`True`, 점수 1.01, 끝 < 시작, 상한 초과, 히스토그램 칸 19개)을 넣으면 / Then `ValidationError`이고 문구에 값 원문이 없다 | R1, R7 | unit |
| AC-2 | Given 세 합성 사실 / When `summary.json`·`config.json`을 만들면 / Then JSON 왕복 값이 같은 사실의 `build_run_payload` 결과(파라미터·태그·지표·결측·시작 태그·outcome·end_time)와 정확히 같고, `config.json`은 15개 파라미터 키마다 값·출처·결측이 계약 표대로다(소급은 `classifier.model`만 `db`, 나머지 `missing`/`not_recorded_at_analysis_time`) | R3, R5 | unit |
| AC-3 | Given LIVE_FULL·BACKFILL / When 표를 만들면 / Then 머리글·열 순서·정렬·숫자 형식(float는 `repr`, `prediction_key` 안의 시각만 소수 3자리, 빈 값은 빈 칸, `true`/`false`)·`prediction_key`가 계약대로이고 입력 순서를 섞어도 같은 바이트다. 사실의 후보·자동 채움·추천 수나 라벨별 구간 수와 행이 어긋나면 머리글만 쓰고 그 부분이 `inconsistent`다 | R4, R5, R6 | unit |
| AC-4 | Given 세 합성 사실 / When 음량·히스토그램 JSON을 만들면 / Then 값·`unit`·092 칸 경계 19개·칸 20개·`missing` 수가 계약대로이고, 없음은 Run 단위 이유(`loudness.values`)·실시간 `not_measured`·소급 `not_recorded_at_analysis_time`, 개수 불일치는 `inconsistent`로 `values`·`counts`가 `null`이다 | R4, R5 | unit |
| AC-5 | Given 세 합성 사실과 경계 입력(음량 1개·2,000개·2,001개·5,000개, D 결측, 범위 밖 구간, 빈 청크 시간) / When SVG 세 개를 만들면 / Then 파형 열 수 `min(N, 2000)`·열마다 최솟값·하위 중앙값·최댓값, 타임라인 4줄·D로 자른 좌표, 분포 두 칸이 계약의 요소·좌표 형식대로이고 결측 부분은 그래프 대신 `missing: <이유>` 글자 하나다 | R4, R5, R7 | unit |
| AC-6 | Given 세 합성 사실 / When `report.html`을 만들면 / Then 계약의 고정 뼈대(CSP 메타, 스크립트·외부 참조 없음)에 요약·파라미터·지표·Run 결측·artifact 결측 표와 SVG 세 개가 파일과 같은 바이트로 인라인되고, 표 값은 `summary.json`과 같다 | R2, R3, R4 | unit |
| AC-7 | Given 세 합성 사실 / When `build_artifact_bundle`을 두 번, 행 순서를 섞어 한 번, 사실을 JSON 왕복해 한 번 부르면 / Then 파일 11개가 계약 경로·순서·`content_type`이고 바이트·`manifest.json` SHA-256이 모두 같으며, artifact 부분 8개가 데이터 또는 결측 하나다. 출력 검사는 통과하고, 금지 문자열(`https://`, `a@b.co`, `<script`, `href=`, 비 ASCII, `=` 시작 CSV 칸)을 넣은 파일 묶음은 `ArtifactPrivacyError`다 | R2, R5, R6 | unit |

## 범위 밖

- **스풀(Z5-Spool)**: 종료 시점 `ArtifactFacts`(또는 바이트)를 재시도 동안 보관하는 저장소와 그 원자성. 결정 D1(아래).
- **업로드(Z5-Upload)**: `ArtifactUpload` 구현, `artifact_uri` → PUT 경로, 헤더·응답 분류. 094 Y1 로컬 확인 뒤. 결정 D2.
- ORM → `ArtifactFacts` 변환(Z2), D `score_histogram` 호출과 `SCORE_BIN_EDGES` 대조(Z4-D), 소급 CLI의 artifact(Backfill).
- 사용자 수정 연결·검증 정답·정확도(X6-Eval), 화면 문구·파형 표시(B·C).
- 원본 영상·음성은 입력조차 받지 않는다(1초 음량만, 082가 오디오 삭제 전에 DB에 저장).

## 결정 기록

- 2026-12-23 설계: Z5를 **생성(104)**과 **보관·업로드(후속)**로 나눈다. 생성은 순수 함수라 Y1·G-Z5와 무관하게 검증할 수 있고, 업로드는 094 7절 미확인 항목(경로·헤더·응답)이 남아 있어 로컬 MLflow 확인 전에는 만들지 않는다.
- 2026-12-23 설계: 입력은 `ArtifactFacts = AnalysisFacts(102) + 분석 키 + 행 사실(구간·트랙) + 음량 + 히스토그램`이다. `summary.json`은 내부에서 `build_run_payload(facts.analysis)`를 불러 만든다 — 다른 경로로 숫자를 다시 계산하지 않는다(R3).
  `payload.py`는 바꾸지 않고 공개 이름만 import한다.
- 2026-12-23 설계: **재시도 복구는 "종료 시점 사실 스냅샷 → 결정적 재생성"**으로 한다. 업로드 재시도 때 현재 앱 DB에서 다시 만들지 않는다:
  (1) 사용자가 종료 뒤 트랙을 고치면 artifact가 첫 종료 Run 값(099 `CONFLICT` 규칙)과 어긋난다. (2) 099 훅은 익명 분석 키만 받으므로 source를 거꾸로 찾으려면 salt로 전체를 훑어야 한다.
  (3) 오디오는 필요 없다 — 입력은 DB 행·082 음량·메인 프로세스 측정값뿐이다. 104는 이 전략이 성립함을 AC-7(JSON 왕복 → 같은 바이트)로 증명하고, 스냅샷 저장은 Z5-Spool로 넘긴다.
- 2026-12-23 설계: artifact 결측은 **부분(part) 단위** 8개로 센다(`ARTIFACT_PARTS`, 분포 그래프는 두 칸이 따로). 대응하는 Run 단위가 있으면 그 이유를 그대로 쓴다(음량 → `loudness.values`, 청크 시간 칸 → `chunks.wall`, 타임라인 → `media.duration_seconds`).
  파일은 결측이어도 **항상 11개 모두** 만든다(결측 표시가 들어간 JSON·SVG) — 업로드가 같은 경로 덮어쓰기라 경로 집합이 고정이어야 남은 파일이 생기지 않는다.
- 2026-12-23 설계: 사실끼리 어긋나면(트랙 행 수 ≠ `tracks.*`, 라벨별 구간 행 수 ≠ `span_statistics.count`, 음량 개수 ≠ `loudness_values`, 히스토그램 합 ≠ 후보 점수 수) **그 부분만** 데이터를 내지 않고 `inconsistent`. Run 지표가 기준값이므로 그와 모순되는 행을 싣지 않는다. 한 부분의 버그로 묶음 전체를 잃지 않는다(102 결정과 같은 원칙).
- 2026-12-23 설계: `config.json` 출처는 089 6절 후보(`code_constant`·`db`·`missing`)에 `runtime`(체크포인트 해시·장치·인식 정책처럼 실행 시 읽은 값)을 더한 네 값이다. 추정해 채운 출처는 없다.
- 2026-12-23 설계: 092 `SCORE_BIN_EDGES`(19개 리터럴)를 artifacts.py에 리터럴로 복사한다(102가 `SEGMENT_LABELS`·`RUNTIME_STATUSES`를 복사한 방식). 계산은 하지 않고 칸 수만 받는다. D 함수와의 대조는 통합 뒤 Z4-D다.
- 2026-12-23 설계: 출력 검사는 **ASCII 전용 + 금지 패턴**이다. 한글 제목 같은 비 ASCII 자유 문자열이 섞일 여지를 바이트 수준에서 막는다. SVG 단독 파일에 필요한 `xmlns="http://www.w3.org/2000/svg"` 한 문자열만 예외로 지운 뒤 검사한다.
- 2026-12-23 설계: 입력 상한은 구간 20,000·트랙 5,000·음량 86,400(24시간)이다. Dev 분석 1(핸드오프 참고값: 구간 863·후보 121·음량 21,846)보다 넉넉하고 묶음 크기를 수 MB 안으로 묶는다. 24시간을 넘는 분석은 후속(Z5-Limits)이다.
- 2026-12-23 설계: 101 **G-Z5는 그대로 닫혀 있다**. 104는 업로더를 만들지 않으므로 Z2는 Dev에서 종료 기록을 켜지 않는다.
- 2026-12-23 T1 검토: 원문 필드가 없는 입력 모델과 합성 입력(`12adfe6`)이 AC-1과 계약 1·2·3·10절과 같다(상수·모델·구조 검사 문구 6개 그대로, 원문 필드 9종·형식 밖 값·구조 위반 → `ValidationError`이고 문구에 값 원문 없음, 상한 경계, 허용 import만). `hide_input_in_errors=True` 추가는 AC-1 수단으로 수용. 문서 정정 없음. T2를 시작해도 된다.
- 2026-12-23 T2 검토: 요약·설정 JSON(`58952f5`)이 AC-2와 계약 5·10절과 같다(정규 JSON 인자·ASCII·NaN 거절, `summary.json` 14키가 102 `RunPayload` 값을 재계산 없이 그대로 보존(왕복 `==`), `config.json` 15키 값·출처·결측이 표와 10절 기대값대로). 문서 정정 없음. T3를 시작해도 된다.
- 2026-12-23 T3 검토: 구간·트랙 표와 표 결측 판정(`4c96374`)이 AC-3과 계약 4·6·10절과 같다(`prediction_key` 089 규칙·`none`, 두 CSV 머리글·정렬 키·`repr` 숫자·빈 칸·`true`/`false`, 뒤집은 입력 같은 바이트, 트랙 검사 5개·구간 라벨 수·model 집합 → `inconsistent`이고 머리글만). 문서 정정: AC-3의 "소수 3자리"가 계약 6절(float `repr`)·10절 기대값(`0.0,5.0`)과 어긋나 "`prediction_key` 안의 시각만 소수 3자리"로 고쳤다(구현은 계약대로). T4를 시작해도 된다.
- 2026-12-23 T4 검토: 음량·가창 점수 히스토그램 JSON과 두 부분 결측 판정(`0384930`)이 AC-4와 계약 4·5·10절과 같다(음량 값·순서 보존·`unit`, 092 칸 경계 19개 리터럴 정확히 같음·칸 20개 재계산 없음, 없음은 `loudness.values` 이유·실시간 `not_measured`·소급 `not_recorded_at_analysis_time`, 길이·합·미채점 수 불일치 → `inconsistent`이고 데이터 `null`). 문서 정정 없음. T5를 시작해도 된다.
- 2026-12-23 T5 검토: 파형·분류 타임라인·분포 SVG와 네 부분 결측 판정(`d9a645c`)이 AC-5와 계약 4·7·10절과 같다(파형 `min(N, 2000)`열·열마다 최솟값·하위 중앙값·최댓값 정수 좌표, 타임라인 라벨 4줄·`start >= D` 건너뜀·D로 자른 소수 3자리 좌표, 분포 점수 20칸·청크 칸 막대와 결측 글자 y 50·160, 결측 SVG `missing: <이유>` 한 줄, 세 고정 입력 결측 전체가 10절 기대값). 문서 정정 없음. T6을 시작해도 된다.
- 2026-12-23 T6 검토: 외부 참조 없는 HTML 리포트(`cc5f18f`)가 AC-6과 계약 8절과 같다(CSP 메타부터 `<body>`까지·`<style>` 한 줄·마지막 `<p>`·`</body>`·`</html>` 뼈대 글자 그대로, 제목·`<h1>`의 키 앞 8자, Run·Parameters·Metrics·Missing in run·Missing in artifacts 다섯 표가 `summary.json`과 같은 값·키 오름차순·`repr` 지표·행 0개면 `<p>none</p>`, 모든 채움 값 `html.escape(quote=True)`, 세 SVG가 끝 `\n`만 뗀 파일 바이트 그대로 인라인). 문서 정정 없음. T7을 시작해도 된다.
- 2026-12-23 T7 검토: 결정적 묶음·매니페스트·출력 검사(`47c8beb`)가 AC-7과 계약 9절과 같다(파일 11개 `ARTIFACT_FILES` 경로·순서·`content_type`, 파일마다 `sha256`, `manifest.json`의 앞 10개 `bytes`·`sha256`·`missing`, 두 번·행 순서 섞음·JSON 왕복 같은 묶음, 부분 8개 데이터 또는 결측 하나, 출력 검사 5규칙 계약 문구·파일 순서·규칙 순서, 금지 문자열 거절과 비공개 표식 미출력). 문서 정정 없음. T1~T7이 모두 끝나 spec-verify를 시작해도 된다.

## 검증 기록

- 2026-12-23 spec-verify (Claude, 단독 검증 슬롯). 커밋 범위 `884c3c1..1c8d0b4`(첫 구현 `12adfe6`의 부모 → T7 검토). 작업 트리 깨끗, 미커밋 변경 없음.
  `884c3c1..1c8d0b4` 변경 파일은 `artifacts.py`·`tests/test_tracking_artifacts.py`·`tests/tracking_artifact_fixtures.py`와 이 스펙의 spec.md·tasks.md 5개뿐이다(`payload.py`·`outbox.py`·102 도우미·`conftest.py`·`test_architecture.py`·의존성·`docs/`·`specs/README.md` 변경 없음).
- **실행한 게이트**(`PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·동기화·네트워크 없음):
  `ruff check .` All checks passed · `ruff format --check .` 731 files already formatted · `mypy` no issues in 102 source files ·
  `pytest -q` **1739 passed**, 8 deselected(e2e), 8 warnings(서드파티 deprecation·librosa, 104와 무관), TOTAL 6135문·1358분기 Miss 0·BrPart 0 **100%**, `src/setlister/tracking/artifacts.py` 268문·88분기 **100%**.
  `pytest tests/test_tracking_artifacts.py -v --no-cov` **149 passed** — tasks.md에 적힌 테스트 함수 27개가 모두 실행 목록에 있다(이름 누락 없음).
- **실행하지 않은 것**: e2e(`-m e2e`, 104는 서버·포트·네트워크를 쓰지 않는 순수 모듈이라 지시상 제외), 실제 MLflow, Dev, 실제 DB·`data/`·`.env`. UI 도메인 없음(화면 확인 해당 없음).
- **AC 대조**(위 실행 출력에서 이름으로 PASSED 확인)

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `test_artifact_inputs_reject_private_fields`(36), `test_artifact_inputs_reject_values_outside_formats`(26), `test_artifact_inputs_reject_structural_violations`(7), `test_artifact_fixtures_are_valid`, `test_artifacts_module_imports_only_allowed_modules` | 통과(unit) |
| AC-2 | `test_canonical_json_is_stable_ascii`, `test_summary_json_preserves_the_run_payload`(3), `test_config_json_records_value_source_and_missing`(3) | 통과(unit) |
| AC-3 | `test_prediction_key_matches_the_089_rule`, `test_segments_csv_columns_order_and_format`, `test_tracks_csv_columns_order_and_format`, `test_table_parts_become_inconsistent_on_mismatch`(9) | 통과(unit) |
| AC-4 | `test_loudness_json_values_and_missing`, `test_score_histogram_json_uses_092_bins`, `test_loudness_and_histogram_parts_become_inconsistent`(6) | 통과(unit) |
| AC-5 | `test_waveform_svg_bands`(5), `test_label_timeline_svg_clips_to_duration`, `test_distributions_svg_panels`, `test_svg_parts_follow_missing_reasons` | 통과(unit) |
| AC-6 | `test_report_html_skeleton`(3), `test_report_html_tables_match_the_summary`(3), `test_report_html_inlines_the_svg_files`(3) | 통과(unit) |
| AC-7 | `test_bundle_has_every_file_in_order`(3), `test_bundle_is_deterministic_and_regenerates_from_json`(3), `test_every_artifact_part_is_data_or_one_reason`(5), `test_privacy_check_rejects_unsafe_output`(20), `test_bundle_never_echoes_private_sentinels`(3) | 통과(unit) |

- **계약 대조**(정적 + 탐침): `artifacts.py`의 `setlister.*` import는 `setlister.tracking.payload`의 1절 공개 이름과 `setlister.tracking.outbox.RunKind`뿐이고, 표준 라이브러리는 1절 목록 안이다. `open`·`os`·시계·난수·환경 변수·네트워크 사용 없음.
  앱 어디에서도 `setlister.tracking.artifacts`를 부르지 않는다(범위 조건). 스펙 diff에 `Any`·`# type: ignore` 없음, 구현 하나뿐인 Protocol·추상 클래스 없음. 테스트의 `setlister.db.models` import는 tasks.md 공통 규칙이 허용한 값 대조용이다.
  탐침(스크래치 스크립트, 커밋 안 함, 합성 입력만): 세 고정 입력 모두 파일 11개가 `ARTIFACT_FILES` 경로·순서(`summary.json` … `report.html`, `manifest.json`)이고, 파일마다 `sha256` = `hashlib.sha256(data)`, `manifest.json`의 앞 10개 `path`·`content_type`·`bytes`·`sha256`과 `missing`이 묶음과 같으며 `summary.json`의 `artifact_missing`과도 같다.
  `summary.json` `metrics`가 102 `build_run_payload(...).record.metrics`와 `==`. `ArtifactFacts.model_validate_json(facts.model_dump_json())` 재생성과 무작위로 섞은(시드 고정 5회) 구간·트랙 행이 같은 묶음(`==`)이다.
  결측 이유가 10절 기대값과 같다 — LIVE_FULL 없음, UPLOAD_FAILED 6개(`loudness.json`·`#chunk_wall`·`plots/waveform.svg` `no_values`, `seg_singing_score_hist.json`·`#singing_score` `not_measured`, `plots/label_timeline.svg` `duration_missing`), BACKFILL `#chunk_wall` `not_recorded_at_analysis_time` 하나. 결측 키는 모두 `ARTIFACT_PARTS`(8개) 안이다.
  출력 검사: 세 묶음 전 바이트가 ASCII이고 `check_artifact_privacy` 통과. CSV만이 아니라 **앞 10개 파일 각각**(JSON·SVG·HTML 포함)에 URL·`a@b.co`·`<script>`·`é`를 덧붙이면 계약 9절 문구 그대로의 `ArtifactPrivacyError`다(40가지 모두). 파일 크기 LIVE `[6183, 1799, 247, 245, 316, 533, 3149, 747, 1966, 14544, 2020]`는 T7 검토 탐침과 같다.
- **남는 한계·후속**: 101 **G-Z5 관문은 열리지 않았다** — 104 Done이어도 Z2는 Dev에서 종료 기록을 켜지 않는다. 종료 시점 사실 스냅샷의 **영속 보관(Z5-Spool, D1)**과 **업로드(Z5-Upload, `ArtifactUpload`·PUT)**는 만들지 않았다(재생성 가능성은 JSON 왕복으로만 증명, 실제 스풀·재시도 경로는 미검증).
  ORM → `ArtifactFacts` 변환·파이프라인 연결(Z2-Pipeline), D `score_histogram`·`SCORE_BIN_EDGES` 대조(Z4-D), 소급 CLI artifact(Backfill), 24시간 초과 분석(Z5-Limits), X6-Eval은 통합 뒤 "후속 연동" 표대로다. 통합 테스트·e2e·실제 MLflow·Dev 확인은 하지 않았다.
  `specs/README.md`는 총괄 담당이라 이 검증에서 바꾸지 않았다.

## 미결 사항

없음(이 스펙 범위 — T1~T7은 아래 결정 없이 구현할 수 있다). 아래는 후속 단계의 결정이며 104의 완료 조건이 아니다.

| # | 질문 | 추천안 | 결정 주체 / 시점 |
|---|---|---|---|
| D1 | 스풀에 무엇을 어디에 두나 | `ArtifactFacts` 정규 JSON(바이트보다 작고 104가 같은 바이트 재생성을 보장)을 outbox SQLite의 새 테이블에, `add_terminal`과 **같은 트랜잭션**으로. `finalized` 뒤 지운다. 대안: 오디오 디렉터리 밖 파일 디렉터리(원자성 없음), 바이트 저장(크기 큼) | A 설계 → 099 outbox 변경이라 새 스펙. Z5-Upload 전 |
| D2 | Y1 확인용 로컬 MLflow 실행 | **로컬 해결(2026-12-23 총괄 보고)**: 격리 `ghcr.io/mlflow/mlflow:v3.18.2`(digest 고정, `--network none`, 합성 데이터)에서 `artifact_uri`의 `mlflow-artifacts:/` 뒤 경로를 `/api/2.0/mlflow-artifacts/artifacts/`에 붙인 PUT 200(빈 응답)·GET 바이트 동일·같은 파일 재전송·덮어쓰기 확인. 근거 `../qa/.agent-reports/orca-handoff/Y1-local.md`. 1 GiB 한도는 Dev에서 미입증 | Z5-Upload는 별도 스펙으로 분리(104 범위 아님). Dev 메모리·재시작·OOM 확인은 G-Z6 |
| D3 | G-Z5를 어떻게 여나 | Z5-Spool + Z5-Upload를 로컬 MLflow로 확인한 뒤 연다. "artifact 없는 v1 Run" 수용은 차선 | 사용자·총괄 |

## 후속 연동 (이 스펙 밖)

| ID | 104가 남기는 것 | 순서·관문 |
|---|---|---|
| Z5-Spool | `ArtifactFacts`(JSON 왕복 안정), `build_artifact_bundle` | D1 결정 뒤. 종료 시점에 스냅샷 저장(오디오 삭제 전후 무관), 재시도는 스냅샷에서 재생성, `finalized` 뒤 삭제. 스냅샷 유실 시 현재 DB 재생성은 **하지 않고** 부분 결측(`not_recorded_at_analysis_time` 아님 — 새 이유가 필요하면 스키마 2) |
| Z5-Upload | `ArtifactBundle.files`(경로·`content_type`·바이트·SHA-256), `manifest.json` | **094 Y1 로컬 확인 뒤**(D2). `ArtifactUpload(key, MlflowRun)` → 스풀 읽기 → 재생성 → 파일마다 PUT(같은 경로 덮어쓰기, 멱등) → 실패는 `TrackingTransportError`로 099 재시도 규칙. `manifest.json`은 마지막에 올린다 |
| Z2-Pipeline | `ArtifactFacts` 필드(행·음량·히스토그램) | 종료 커밋 뒤 102 사실과 **같은 시점**에 행을 읽어 만든다(089 `prediction_key`는 분석 키로 생성). 예외는 넓게 잡아 기록만 건너뛴다. **G-Z5 전에는 Dev에서 켜지 않는다** |
| Z4-D | `ScoreHistogramFacts`(092 `ScoreHistogram` 이름), `SCORE_BIN_EDGES` 리터럴 | D 통합 뒤 `score_histogram(scores)` 결과를 사실로, 칸 경계 리터럴 대조 테스트 |
| Backfill | 소급 사실로도 같은 묶음 | 089 7절 CLI가 읽기 전용 DB로 `ArtifactFacts`를 만들어 즉시 업로드(스풀 불필요). `tracks.as_of`가 실행 시각이라 재실행마다 `summary.json`이 다를 수 있다(덮어쓰기) |
| Z5-Limits | 상한(구간 20,000·트랙 5,000·음량 86,400) | 24시간 넘는 분석은 음량 다운샘플 artifact 설계 뒤 |
| X6-Eval | `tracks.csv.prediction_key` | 수정 연결·검증 정답 확정 뒤 `evaluation` 확장, 스키마 `2` |
| G-Z5 | — | D3. 그 전까지 Z2 종료 기록 Dev 비활성 |
