# 037 계약

## 순수 triage

`src/setlister/pipeline/assisted_review.py`는 MLflow/torch/웹 의존이 없다. frozen/extra forbid DTO.
`DraftCandidate`: item_id/video_id/start/end, top1_id/top2_id, score/second_score, secondary_id,
window_agreement(0~1), threshold, margin_threshold(default0.05). 점수는 finite다.
`DraftDisposition`: auto_deferred / needs_review / auto_suggested.
`triage(candidate) -> TriageResult(disposition, reasons:list[str])`:
score<threshold이면 자동 보류(곡명 비움). 그 외 margin<0.05, top1!=secondary, window_agreement<0.7이면 확인 필요.
나머지는 자동 초안이며 human_confirmed가 아니다. 경계는 >= 통과하며 margin 비교는1e-12 부동소수 허용오차를 쓴다.
processing_error는 별도 task 상태로 취급한다.
`audit_windows(video_id, duration, seed=37, count=3, length=30) -> list[AuditWindow]`는 hash seed 기반으로
영상의 세 시간층에서 각각 하나를 고른다. 너무 짧은 영상은 한 구간이다. metadata/설정과 함께 추론 전에 저장한다.

`ReviewDecision`: confirm/correct/not_singing/unsure.
`ReviewAction`: item_id, decision, song_id(str|null), actor(str default local_operator), recorded_at(aware datetime),
audit_label(singing/talk/bgm/uncertain|null). audit label은 표본의 가창 유무를 별도로 보존한다.
`validate_action(action, item_id, suggestion_id:str|null, catalog_ids)`는 confirm일 때 제안 곡과 일치, correct는 알려진 ID,
not_singing/unsure는 null만 허용한다. 미확정은 NONE이 아니다. 실제청취·독립검수 여부를 자동 주장하지 않는다.

## 실행기·자료

`scripts/assist_037.py`: init / download --video / segment --video --chunk / recognize --video --limit /
status / log. 서버는 별도 assist_037_server.py --port 8765다. 저장루트 E:/TrackSync/experiments/review-037.
video 목록·chapter/csv/모델인덱스 hash·audit windows·고정 threshold·거리·seed를 init에서 동결한다.
각600초 청크별 PANNs1초 frame cache→전체 영상 merge/candidate_spans(MIN30, gap10)→각실제후보20초/10초 windows 검색이다.
segment의 --count는1~5개 청크를 같은 프로세스에서 순차 실행하며, 각 청크의 파일/진행/재개 지점은 별개다.
원본 입력은 모델용 임시파일이며 완료 후 삭제한다. vector/score/작은metadata/hash만 보존한다.
후보별 vectors/<item>.npz에 두 모델 query vectors·검색 window·decoded wav SHA를 함께 보존한다.
log는 완료된 실제 출력/설정/실행 영수증/입력 hash를 MLflow에 기록한다. trace는 실제 추론의 재실행이 아닌
recorded_output 게시임을 태그에 표시하고, 정답/정확도 없이 자동 초안·보류·사람 판정 수만 기록한다.
초안이 나오기 전 임의의 정상/보류 숫자를 채우지 않는다. pending/running/error/done과 에러 원문을 기록한다.
CLEWS/CQTNet은 기존033의 L2 cosine 단위 인덱스를 사용한다. 수락/보류 기준은 primary CLEWS의
threshold0.6362808346748352다. CQTNet은 top1 비교용이며 별도 threshold를 적용하지 않는다.
이는 서비스 보정값이 아니다. checkpoint/CUDA/패키지는 별도 GPU 환경에서 고정하고 앱 lock을 변경하지 않는다.
PANNs checkpoint 공식 Zenodo3987831 Cnn14_DecisionLevelMax_mAP=0.385.pth, publisher MD5
70539c43c18b6a289b3199c503a82c5a와 SHA256/size를 확인한다.

## 로컬 API/저장

서버는127.0.0.1:8765만 bind한다. GET /api/state는 immutable config+실제 진행/candidate/triage와 saved actions를 반환한다.
POST /api/review는 ReviewAction을 검증해 JSONL에 append하고200/유효action을 반환한다.
잘못된 JSON/동작/ID/actor는400, 없는 item은404, 다른 Origin은403이다. GET /api/export는 assisted JSON을 내려준다.
기록은 schema_version=37, dataset_role=assisted_review, eligible_for_independent_test=false다.
사람의 원클릭 판정 범위는 displayed_window_identity_only다. 짧게 재생한 곡의 동일성 확인이며,
전체 가창 경계·긴 구간의 모든 곡·실제 청취 완료를 자동 인증하지 않는다.
로컬 저장 후 기존037 MLflow run에 action 사본·현재 판정 수·해당 trace feedback을 비동기로 연결한다.
MLflow 장애가 로컬 저장을 실패로 바꾸지 않는다. sync 상태/오류를 보존하고 다음 조회/서버 재시작 시 재시도한다.
합성 화면의 feedback은 CODE source이고 실제 사용자 action만 HUMAN source다. 표본은 action artifact에 남긴다.
기존036 JSON·localStorage key는 그대로 둔다. /legacy/에서 기존 화면/packet을 제공하며 자동 변환해 덮어쓰지 않는다.

## 화면

`scripts/assist_037.html`. 확인 필요가 기본 탭, 자동 정리/보류와 품질 표본은 별도 탭이다.
한 번에 한 항목: 재생·제안 곡·사유·맞아요/다른 곡/노래 아님/모르겠어요. 곡 교정 선택 시에만 카탈로그 검색을 연다.
예측을 확률/정확도%로 표시하지 않는다. timestamp/원점수/구간입력은 고급 펼치기에 둔다.
판정은 서버 자동 저장하고 완료목록에서 언제든 수정 가능하다. 매번 이름·근거·JSON 저장을 요구하지 않는다.
API/분석/빈 목록·진행 중·처리 실패·저장 실패/성공을 한국어로 표시한다.
표본의 모델 제안은 UI/API audit item에서 숨기며 사용자는 가창 여부와 알려진 곡/미확정을 기록할 수 있다.
표본은 선택형이며 건너뛰어도 다른 항목 작업을 막지 않는다. 표본 미검수를 완료로 세지 않는다.
화면과 JSON에서 auto_suggested/auto_deferred/human_confirmed/unsure/processing_error 계보를 구별한다.

## 평가 해석

사용자가 제안을 보고 교정한 자료는 assisted annotation이다. 기존3개 영상의 기존036 test 제안 역할과 혼합하지 않는다.
예외 확인률/표본 결과는 전체 인식 정확도가 아니다. 미검출·자동 보류·모델 공통 오답은 작은 무작위 표본으로도 남을 수 있다.
서비스 평가/020 연결은 이 기록과 별도 독립 검증 근거를 보고 결정한다. 62챕터 전수 완료 게이트는037에 없다.
