# 054 계약

## 순수 보정 비교

`setlister.pipeline.calibration_policy`의 `ScoreDirection`은 `lower`/`higher`다.
`CalibrationObservation`은 frozen/extra forbid이며 case_id/source_id/predicted_song_id/유한 score,
051 CaseLabel과 expected_song_id를 가진다. expected ID는 known일 때만 필수다. case_id는 입력 전체에서 유일해야 한다.
`calibration_frontier(observations,direction,target_precision=0.95)`는
reject-all(None)과 모든 서로 다른 **라벨 확정 관측 score**를 threshold로 사용한다. lower는<=, higher는>=.
동점 점수는 통째로 수락한다. unresolved는 피팅 후보/성능 분모에서 빼고 수락 수를 별도로 남긴다.
known의 예측ID가 틀리면 wrong_known, outside/non_singing 수락도 오답으로 계산한다.
`threshold_summary(observations,direction,threshold)`는 같은 집계를 고정 threshold에 대해 계산하여 영상별 재피팅을 막는다.
중복case_id와 유한하지 않은 threshold는 거절한다.
정밀도는 correct/accepted_labeled(0이면null), 채움은 correct/known(known0이면null)이다.
목표는0과1사이 유한 실수이며, 후보가 empirical_precision>=target이고 correct>0일 때만 적격이다.
correct 최대 → wrong 최소 → 더 엄격한 threshold(lower작음/higher큼) 순으로 고른다.
없으면reject-all을선택한다. frontier/선택결과에 role calibration/independent_evaluation=false/service_approved=false를 고정한다.
이는 같은 자료로 고른 **보정 관측값**이고 독립 성능/통계 하한이 아니다.

## 입력 동결과 추출

`scripts/prepare_054.py --root <054> --source <052> --reference-root <047>`.
실자료 root E:/TrackSync/experiments/review-054, source seal
`97e12c6eaf29f4d4cdfd790d7a5a71a852b6947a50bae1921e4ab858df5e2d26`, packet
`deea05e8310f4ff4ab663c3b86d1f1b2759545d74eff15d074097c7f2351fe6c`.
BlindStore 읽기/validate_review/export 대조만하고 save/seal을호출하지않는다. 원래12판정·7known/2outside/3talk를보존한다.
out-of-catalog는 엄격한 metadata 미발견 선언이며 완전한 작품/버전 정체 증명이 아니다.
고정 references.npz/model-plan/reference-plan/reference-manifest bytes와 원래052 packet/review/append기록/봉인근거를 복사한다.
manifest의 files/external/source_seal은 기존045 verify_root와 호환하고 모델·코드·원본 변조를 거절한다.
protocol은 calibration-only/20초/batch1/seed33/float32/target95/기존cosine0.6362808346748352를 명시한다.
기존 raw fit_raw_rule는 baseline이며 새 경험적 threshold 후보와 구분한다.
입력잠금은 모델점수를 계산하기 전에 만들고, 라벨은보정용이므로잠금전에읽었다는시점을명시한다.

`scripts/run_054.py --root <054> --limit N --max-seconds 480`.
공유 embed_045.run(stage=queries,split=calibration)만 호출한다. wrapper/모델·추출코드·protocol SHA를
run-control-lock에 묶어 첫 추론 전에 고정한다. limit1~4/max-seconds30~480, 참조모델 재추론금지.
다운로드 section/디코드 길이/임시파일 삭제/실패·재사용은 기존045 검증을 그대로 쓴다.
query part는총12개, shape(1,1024)float32/raw+norm 보존, 405곡810참조는 bytes 동일하다.
기존data/와다른실험root/모델은변경하지않는다. 무거운패키지추가/새venv없음.

## 결과 동결

`scripts/evaluate_054.py`는 입력잠금과완료12개part를검증한뒤 분석코드/입력/벡터SHA를별도analysis-lock에묶고계산한다.
기존 evaluate_045.rows_for/summarize를 재사용해 전체 raw/cosine405순위와 기존baseline을 남긴다.
두 방향의 새 frontier·선택후보/영상별 집계/051 Gate를 별도로 계산한다. 전부calibration이다.
전부거절·known0·수락0·미확정은0%/100%로꾸미지않고null/제외수를명시한다.
선택후보의 수락을051 PrecisionEvidence(role=calibration,consumed=true,같은calibration source)로전달한다.
같은영상의반복창/선정편향/통계미달·독립성미확인을그대로차단하고서비스승인false를유지한다.
원래labels/strict resolve_identity는수정하지않는다. 라벨과다른출력때문에expectedID를바꾸지않는다.
재실행은입력/code/result SHA가같을때검증재사용하고새scoring은하지않는다.

## 기록·검증·후속 경계

`scripts/log_054.py`는 새 calibration 결과 run/Dataset12(봉인사람선언)/recorded_output Trace12+
readiness Trace/검증보류 Issue를연결한다. Trace 게시시간은 실제추론시간이아니다.
처음052 preparation Dataset의빈expectations와기존primary/모델/참조·MLflow부모들을유지한다.
자료/코드/전체순위/후보전부/실패·추출 provenance/봉인/동결규칙·버전과E/F SQLite온라인백업·bundle을보존한다.
새UI/API/DB변경없음. 실제오디오를합성unit테스트에쓰지않고실험I/O로구분한다.
완료후유효비어있지않은후보가있으면다음새test조건설계를구체화한다. 사람이필요한정답은준비후에만요청한다.
후보가없으면거절전부의원인과실제한계를남긴다. 목표95%로정답을고치거나기존test를독립평가로재활용하지않는다.
