# 059 계약

실험 root는 `E:/TrackSync/experiments/review-059`, metadata 발견은 `reference-059-discovery`다.
058 결과 SHA `d2f7538f8ab073b6e0f2c17419482331315757ef5066992dc00da1ef98bdc3a0`,
현재 참조 SHA `065843a0ca65e3193a80dd61090c10a4a0d7ca2378569cd4dabfa6a4d9cf47d8`를 기준으로 한다.
058/057/056과 원본 모델·코드는 변경하지 않는다. `prepare_058.sha`의 streaming SHA를 사용한다.

`scripts/audit_059.py`는058 verify/실제 소비 receipt/12원문·query SHA/전체405곡 순위와
원래054 reference-plan/045 참조 parts의 네 곡 ID·2행·유한값·구간을 연결한다.
임베딩 오류와 신원 오류의 가능성을 분리하고 직접 청취로 원인을 확정하지 않는다.
대상은 it378048661/it1806264606/s014, 대조는 it1337476500으로 고정한다.

`scripts/discover_059.py`는 제공자US/KR lookup 원문과 요청·수집일·SHA를 저장한다.
같은trackId에서 확인한 title/artist alias만 허용한다. YouTube Music 검색/lookup 결과는Music ATV만 받는다.
`prepare_056`의 normalization/album 규칙과 기존Music 검증·고정창 함수를 재사용한다.
공개/not_live/Provided to YouTube/자동생성·주가수·앨범·길이 max(3초,2%)·금지 버전을 검사한다.
Music 기본 곡명은 동일trackID 제공자 alias와 정확히 일치해야 한다. 영상 표시 제목은 기존alias와의 일치 또는
기본 곡명의 정확한 두번 반복만 허용한다(Rain Drop (Rain Drop) 같은 표시). 추가 단어/버전은 허용하지 않는다.
원문/기본명/표시명/적용 규칙을 모두 보존한다. 이 표시 규칙은 새참조 추론 전에 정하며 query점수/정답을 수정하지 않는다. 적격 후보는 길이차 오름차순/videoID 사전순이다.
동일 title만으로 새 providerID나 다른 버전을 연결하지 않는다. 원문 응답·모든 후보 판정·held 이유를 보존한다.
선택 대상은 posthoc이지만 source_selection_used_query_scores=false이며 새음원 추론 없이 선택한다.

`scripts/prepare_059.py`는 source-plan·058의12query/원문·baseline 참조·모델plan·발견 원문/코드 SHA를 동결한다.
실행 lock은 신구 추출/evaluation/adapter 코드와 source-plan을 추론 전에 묶는다.
`scripts/run_059.py`는 파일을 변경하지 않고 `embed_056.run`을 동일 스키마로 재사용한다.
기존 extractor의 execution-lock 외에059 코드 lock을 먼저 만들며 limit<=2,max_seconds<=480으로 실행한다.
실패 metadata를 남기고 다른 창/음원으로 바꾸지 않는다. 성공/실패 후 임시오디오를 삭제한다.

`scripts/evaluate_059.py`는 `evaluate_056.score_rows`/`replace_reference_rows`와 기존threshold/rank 순수 함수를 사용한다.
058 baseline의 전체405곡 순서·점수를 raw1e-10/cosine2e-6 이내로 재현한다.
query12개를 재추론하지 않고, 원래strict 선언을 그대로 사용해 신구조건을 비교한다.
고정cosine threshold만 적용하고 raw는 순위 진단이다. 새 threshold 후보/frontier/피팅은 만들지 않는다.
교체되지 않은401곡/802행(held가 있으면 더 많음)은 바이트 동일해야 한다.
새condition은 posthoc_exploratory_development/independent_evaluation=false/service_approved=false다.
058 test를 소비한 상태로 유지하며051의 새로운 test 근거로 집계하지 않는다. 수락0의 정밀도는null이다.
조건/출력 SHA receipt가 있으면 재계산 없이 검증·재사용하며 변조를 거절한다.

`scripts/log_059.py`는058의 정답 Dataset을 source_dataset_id로 참조하고 새 정답 Dataset을 만들지 않는다.
실제참조추론4Trace(held이면감소)+신구비교Trace/Issue를 recorded_output으로 남긴다.
추론 시간은 parts metadata이며Trace 게시 시간을 inference latency로 표시하지 않는다.
기존10run/7Dataset/6Issue, 보호199/원본 SHA를 검증하고 새 게시 receipt의 재실행은run/Dataset 추가0이다.
E/F 증분 백업·SQLite integrity·이전 모델/원본 복원계보·최종git bundle/코드/보고를 확인한다.
다음 단계는 결과에 따라 별도 새자료 검증 준비 또는 더 필요한 모델/데이터 결정이며 사람 검수는 실제 필요할 때만 요청한다.
