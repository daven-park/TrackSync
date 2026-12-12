# 035 계약

## 순수 평가 인터페이스

`src/setlister/pipeline/recognition_observability.py` (MLflow 의존 없음).
모든 DTO는 frozen/extra forbid다.

- `ExpectedQuery(expected_song_id: str | None)` — 필수 필드. null=명시적 NONE, 비어 있지 않은 문자열=SONG. 누락/빈 문자열은 오류.
- `RankedCandidate(song_id: str, score: float)` — 비어 있지 않은 ID, finite 점수.
- `RetrievalPrediction(candidates: list[RankedCandidate], accepted: bool)` — 1~5개 순위 후보.
- `RetrievalAssessment(top1_correct: bool | None, top5_correct: bool | None, decision_correct: bool,
  correct_accepted: bool, false_accepted: bool, none_rejected: bool | None)`.
- `assess_retrieval(expected: ExpectedQuery, prediction: RetrievalPrediction) -> RetrievalAssessment`.
  SONG: top1/top5는 순위 포함 여부, decision_correct와 correct_accepted는 정답1위 수락일 때만 true.
  NONE: top1/top5=null, decision_correct/none_rejected는 거절일 때 true.
  false_accepted는 수락했으나 SONG 정답1위가 아닐 때 true.

## 실험 CLI

`scripts/observe_035.py` — `.venv-gpu/Scripts/python.exe scripts/observe_035.py --storage E:/TrackSync/experiments`.
tracking URI `http://127.0.0.1:5050`, experiment `TrackSync/recognition-validation` (기존1).
오직 로컬 기존 서비스/명시적 저장경로를 사용한다. telemetry off, 평가 worker1, trace 동기 로깅.
stage `datasets`, `smoke`, `verify-smoke`, `evaluate`, `verify`로 분리해 재개한다.
verify-smoke는 외부 subprocess timeout60초로 제한하며 저장한 ID를 사용한다. 인증/429 등은 중단한다.

native 개발 Dataset:52records, `inputs={query_index:int}`, expectations는
`{"recognition_target":{"expected_song_id":str|null}}`이다. MLflow3.18 Expectation이 최상위 null을 거절하므로
명시적 NONE을 객체 내부에 보존한다. 최초 단순 null Dataset은 superseded 태그로 이력을 남긴다.
tags에 video_id/chapter/label SHA/development. SKIP은 제외한다.
draft Dataset:62records, 입력video_id/chapter_index/start/end, tags에 챕터제목·unreviewed·검수링크·proposed_role,
expectations와 outputs는 넣지 않는다. 독립 검수가 끝나기 전 평가 입력으로 쓰지 않는다.
Dataset은 내용 SHA를 포함한 이름과 artifact JSON snapshot으로 식별한다. 기존 레코드에 조용히 덮어쓰지 않는다.

실제 root 요청은 query_index만 받고 모델별 고정 cache를 검색한다. 정답은 scorer에서만 쓴다.
span은 cache load(벡터값 대신 shape/hash), retrieval(곡별maxcosine top5), threshold decision(고정값·수락여부)다.
실행모드 `cached_vector_replay`, dataset_role `development`, model_inference_executed `false`,
source_spec `033`, collector_spec `035`, provenance_complete `false`를 run/trace에 표시한다.
code scorer는 SONG top1/top5, decision_correct, correct_accepted, false_accepted, none_rejected다.
해당하지 않는 SONG/NONE scorer는 빈 feedback 목록으로 적용 제외한다. LLM API를 사용하지 않는다.
하나의 `retrieval_assessment_v1` 코드 scorer가 적용 가능한6개 필드의 Feedback을 반환한다.
같은 함수의 소스를 Judges registry에 등록하지만 sample/monitor/start 작업은 실행하지 않는다.
로컬127.0.0.1 서버에서만 `MLFLOW_SERVER_ENABLE_CUSTOM_SCORERS=true`로 명시적으로 허용한다.
등록은 외부 공급자나 LLM 자격 증명이 필요 없고, 원격 서버로 공개하지 않는다.
run별 service_metrics 분모/분자를 별도 남긴다. 전체 판정 정확도와 accepted precision은 다른 수치다.

MLflow artifact: Dataset JSON·실제 predictions/assessments·소스/라벨/설정 JSON·벡터 hashes·환경·실행 제한.
원본오디오/비밀은 수집하지 않는다. 기존033 results/catalog/answers/캐시는 변경하지 않는다.
stage 결과 receipts는 `E:/TrackSync/experiments/observability-035/`에 저장한다.

## UI·운영

GenAI view에서 Traces·Datasets·Evaluation runs·Dashboard를 조회한다.
native Dashboard의 실행시간/오류와 평가 지표는 이번 cache 검색 측정이다. 모델 추론 latency나 비용으로 표시하지 않는다.
Judges의 코드 규칙은 등록하고 Judges/Issues의 자동작업은 연결하지 않는다. Windows 로컬 MLflow의 background job 제한도 기록한다.
실제 CLEWS false_accepted Trace에 한해 `mlflow.genai.create_issue`로 correctness/pending 수동 Issue를 만들고
IssueReference assessment로 연결한다. 원인은 미확정이며 legacy 정답의 독립 검수도 미완료라고 설명한다.
CLI `issues` stage는 저장된 평가 ID와 assessment를 읽고 생성하며 검색을 다시 실행하지 않는다.
F: backup은 SQLite online backup API·artifact/snapshot/receipt 사본을 사용하며 기존 backup을 지우지 않는다.
