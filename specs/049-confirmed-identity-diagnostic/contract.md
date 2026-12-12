# 049 계약

## 입력과 불변 경계

- primary: E:/TrackSync/experiments/review-047/test-results.json
  SHA0e408b7fc0d2fdf8098c836c84e1093a18f0c1b624e02b34fc9f3c3a4441cb44.
- lock/receipt/원래ReviewDocument/046봉인/405catalog/전체순위/수락 결정은 읽기 전용이다.
- proposal: E:/TrackSync/experiments/review-047-identity-audit/proposal.json, 과거pending 상태를 덮어쓰지 않는다.
- confirmation: 같은폴더 confirmation-20261124T005357693444Z.json.
  원문답변=`맞아 두개는 해당 노래들이야`, 기록시각은 파일생성시각이며 메시지 원시 timestamp는 미제공(null).
  두 proposed_song_id/identity/원래제목·가수가 제안과 같고 confirmation_after_primary_results_seen=true다.
- protected baseline: review-048/baseline/manifest.json의199개 원본SHA.

## scripts/audit_049.py

`--root` 기본 E:/TrackSync/experiments/review-049,
`--primary`, `--proposal`, `--confirmation`, `--catalog`, `--protected-manifest`로 명시적 입력을 받는다.
catalog는046의 review-data.json에 동결된 metadata다. 입력/분석코드 SHA를 root/manifest.json으로 잠근다.
새 출력은 exclusive-create(`x`)만 사용한다. 재실행은 동일입력/동일산출물SHA를 확인해 재사용한다.

순수 거리/모델계산은 하지 않는다. full ranking의 ID 순서로 expected rank만 찾고
047 row의 raw_pilot/legacy_cosine accepted/song_id를 그대로 사용한다. threshold/rule을 재적용하지 않는다.
두확인은 원래unknown선언과 원문이 정확히 같고 해당 canonical ID/title/artist가 동결catalog에 있어야 한다.
중복/미존재identity/정체임의치환/부분순위/입력변조를 거절한다.
기존known은original_known, 확인2개는confirmed_after_test로 분리한다.
나머지unknown은still_declared_outside이며 실제작품부재의 증명이 아니다.

출력: manifest.json, identity-mapping.json, diagnostic.json, receipt.json.
diagnostic에 primary_summary(그대로), post_test_summary, rows(원래선언/매핑·새해석·원래수락·순위),
post_test=true, independent_evaluation=false, service_approved=false, inference_executed=false를 명시한다.
순위 n/top1_hits/top5_hits/top1/top5/mrr, 정책 accepted_labeled/correct_known/wrong_known/known_rejected/
unknown_false_accepts/observed_precision/known_correct_fill/unknown_false_accept_rate를 명시한다. 0분모는null.
확인2개 밖의 원래 매핑·수락 결정을 바꾸지 않는다. 원래결과·의미확인·사후해석을 구분한다.

## scripts/log_049.py

새 run은049-post-test-confirmed-identity-diagnostic, dataset_role=post_test_diagnostic_not_independent,
parent_primary_run=047 run. 원래run의tags/metrics/params/Issue와 기존047/046Dataset을 변경하지 않는다.
새 Dataset5행의 expectations는 원래선언/primary_resolution/별도post_test_resolution/확인SHA를 함께 보존하며
is_new_independent_label=false, predictions_seen_at_correction=true로 표시한다.
5 recorded_output Trace+readiness Trace는 inference 재실행/실제추론시간이 아님을 명시한다.
새 readiness Issue는 두정체확인완료와 남은 known누락/raw거절/소표본·선정편향을 구분한다.
수치는 post_test_ prefix, 분자/분모와0분모누락 정책을 유지한다. 수락정밀도1/1을 서비스100%로 표현하지 않는다.
게시receipt/입력SHA로 재사용을 검증한다. E/F SQLite online backup(integrity_check)/아티팩트SHA/Git bundle을 남긴다.

서비스API·DB·UI변경이 없으며 브라우저 확인은 대상이 아니다. 기존 검수5개를 다시 봉인하지 않는다.
