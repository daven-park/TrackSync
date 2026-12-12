# 064 계약

root E:/TrackSync/experiments/review-064,source review-063.
prepare_064.py: verified_seal(source), verify(root), prepare(root).
validate063/새versionedBlindStore로전체8개·single reviewer·ready_to_seal·원문export와sealed review를대조한다.
packetSHA530285a3146dbada85c86f79d87143a91ca32c8f8275effea1dfc640149fdfa5,
seal e1bb592c4f15e45c52e3a64bfd34ea61d082799cbab0776c5974127f305e4976을검증한다.
calibration role/synthetic=false/recognition_scored=true/predictions_exposed_to_reviewer=false·listened=true/predictions_seen=false,
protocolSHA·packet/원문각1span·preparation<review시간을검증한다. 사람대신새봉인을생성하지않는다.
source전체와선정8개벡터/405곡810참조·모델plan/θ0.5815728306770325·전체47점수를동결한다.
원문·pendingDataset/과거결과를수정하지않는다. 8개는소비된목적성개발진단이며새독립test가아니다.

analyze_064.py: diagnose(rows,catalog,provider_plan), compare(root).
원래span과source의score/ranking/selection_reason을보존한다. 원문strict와동결동일providerID완전alias만파생연결한다.
shape/norm/참조/원래querySHA를검증하고score재계산은source062의원본순서/1위/수락·float32허용치검증을재사용한다.
외부검색/모델예측/발음/번역/부분문자열로gold identity를추측하지않는다.
원문가창/토크/BGM/미확정과known/outside를분리하고고정정책만대조한다.
known0이면rank/known fill의평가가능성=false,수락0이면정밀도null이다. 목록밖/비가창거절비율은조건부개발진단이다.
precision gate는DEVELOPMENT/consumed=true/목적성비확률표본/독립성미확인으로차단한다.
전체47개/운영정확도·서비스95%를이8개에서추정하지않는다.
수치/identity 판정근거·coverage-gap 후보·다음자료개선안을저장한다. 새모델/참조추론/학습/θ보정은0이다.

log_064.py는rawhuman-goldDataset8에original_span과원문strict identity를넣고파생해석은별도Trace/artifact로보존한다.
기존063 Dataset8의expectations는빈값으로유지한다. 부모15run/8Dataset/11Issue·원본/보호199SHA불변·재게시0을확인한다.
새run은posthoc_development_diagnostic/independent_evaluation=false/service_approved=false다.
Trace시간은모델inference latency가아니다. E/F onlineSQLite/artifactSHA·063원본/모델복원계보·최종bundle을검증한다.
