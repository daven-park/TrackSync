# 055 계약

## 순수 진단

`calibration_audit.source_holdout(observations,direction,target_precision=0.95)`.
입력은054 CalibrationObservation이다. source ID를정렬해하나씩통째로제외하고나머지만
기존 calibration_frontier에전달한뒤 선택threshold를제외source의threshold_summary에적용한다.
fold별training_source_ids/training_case_ids/held_source_id/held_case_ids·정책과평가지표를남긴다.
합계정밀도는정답합/수락합(수락0null),채움은정답합/known합(known0null).
단일source는빈학습→reject-all,빈입력은fold0/분모null. 중복case/잘못된목표는거절한다.
항상 role=calibration_source_holdout/independent_evaluation=false/service_approved=false다.

`ConfidenceObservation`은CalibrationObservation에유한nonnegative raw_distance/cosine_margin을추가한다.
score는cosine이다. `confidence_dominators(cases,reference_song_ids)`는정답known top1에대해확정오답known/outside/non_singing 중
raw_distance<=정답,score>=정답,cosine_margin>=정답을모두만족하는case ID를정렬해남긴다.
unresolved는오답근거로쓰지않고ID중복은거절한다. catalog ID는비어있거나중복될수없으며예측/known expected가그밖이면거절한다.
점수동점은지배관계에포함한다.
반환은correct_case_id/unsafe_case_ids이며3특징을모두단조롭게신뢰하는규칙의조건부한계만뜻한다.
라벨/정체/원인을바꾸거나일반ML모델의한계로해석하지않는다.

## 저장 결과 진단

`scripts/audit_055.py --root E:/TrackSync/experiments/review-055 --source <054>`.
`--reference-parts-root`는원래045의part근거위치이며합성검사에서임시fixture를주입할수있다.
054 calibration-results/receipt/input·identity·analysis잠금의SHA와참조SHA를검증하고원본을읽기만한다.
source의raw/cosine상위점수와동일한metadata-resolved label로두방향source_holdout을계산한다.
1·2위차이계산에는catalog와각ranking에최소2개후보가필요하며부족하면진단을거절한다.
core코드/입력SHA와전체fold/지배근거를manifest와audit.json에보존한다. 재실행은SHA검증후재사용한다.
원래strictknown7/metadata8과선택/평가가동일보정자료인것을보존한다.
참조길이는원래045parts/refs의각NPZ·metadata와054참조의해당vectors가일치하는경우만사용하고
원곡전체길이와대조한다. 원곡내preview offset/정확가창내용은미확인으로명시한다.
이미저장된벡터만읽고새임베딩/오디오다운로드·모델/참조·라벨/054결과변경은하지않는다.

## 기록과 후속 경계

`scripts/log_055.py`는054Dataset을읽기참조하는새recorded_output 진단run과fold/요약Trace를만든다.
새Dataset/사람정답/추론은0이다. 부모6run/5Dataset/3Issue의원래상태와보호파일을유지한다.
전체근거·실패/한계·조건·코드와E/F SHA/부모DB복원계보/bundle을보존한다.
다음새모델/참조조건이필요하면기존baseline을유지하는구체적실험을제안한다.
미확인원인을확정하거나새조건실험을현재독립성능으로바꿔표시하지않는다. 새사람청취는준비가필요할때만요청한다.
