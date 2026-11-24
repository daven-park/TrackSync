# 051 계약

## 방법과 수락case

`setlister.pipeline.precision_validation.exact_binomial_tail(correct:int,total:int,precision:float)->float`
P[X>=correct | total,precision]을log-gamma/재귀PMF/합산으로계산한다. correct0이면1,전부맞으면precision^total이다.
0<=correct<=total,정수카운트(bool제외),0<precision<1 유한값이아니면ValueError다.
조합/점근정규근사로대체하지않는다. [NIST 정확이항 단측방법](https://itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbino.htm)을근거로한다.

AcceptedCase: case_id/source_id/predicted_song_id(비어있지않음),label=known|outside|non_singing|unresolved,
expected_song_id는known일때만필수며다른라벨일때null이다. 전부수락된표본이므로거절case를섞지않는다.
PrecisionEvidence: cases,reference_song_ids,role(development|calibration|test|post_test),
development_source_ids/calibration_source_ids,consumed,labels_blind_and_sealed,policy_locked_before_test,
probability_sampled,independence_attested,fixed_sample_size,provenance_verified.
flags는명시하지않으면false이며엄격타입/extra금지다. consumed는안전한기본값true다.
source_id는영상단위이며case_id중복/case의known expected정합성은검증오류다. 같은영상인접창독립성을자동증명하지않는다.

`evaluate_precision(evidence:PrecisionEvidence,target_precision:float=.95,confidence_level:float=.95)->PrecisionGateResult`
known이며예측ID=expected면정답,다른known/outside/non_singing이면오답,unresolved는미확정이다.
observed_precision=correct/(correct+incorrect),conservative_precision=correct/전체수락표본,0분모null이다.
미확정은제외수를숨기지않고자동차단한다. 이항계산은보수적으로미확정도비정답으로포함한다.
목표에대한tail<=1-confidence이고표본>0이면statistical_target_met=true다. 이는독립·고정표본가정하의통계조건이다.

## 게이트

blockers는StrEnum: wrong_role/consumed_test/source_overlap/repeated_source_samples/no_samples/unresolved_labels/invalid_catalog_id/
labels_not_blind_sealed/policy_not_locked/not_probability_sample/independence_unconfirmed/not_fixed_sample/
provenance_unverified/statistical_target_not_met.
영상ID는test의cases에서얻고development/calibration영상과겹치면차단한다.
단순정확이항모드는영상당1수락표본만허용하고동일source_id중복이면차단한다. 더많은동일영상표본을쓰려면별도의그룹상관추론이필요하다.
서로다른영상도독립성을자동증명하지않으므로independence_attested가별도로필요하다.
선언검사는형식·계보검사이며사람의실제청취/통계적독립성보증이아니다.
precision_gate_passed는blockers가없을때만true,service_approved는항상false다.
목표·신뢰수준·분자/분모·오류/미확정·p_value를응답에포함한다. 목표95%와신뢰수준95%는서로다른값이다.

## scripts/validate_051.py

root E:/TrackSync/experiments/review-051. 기본입력은049사후진단의legacy_cosine수락case만가져온다.
050의사용자95%선택SHA와049/047입력·출력계보를검증한다. known의정답은원래049해석을재사용하며새라벨/추론을만들지않는다.
role=post_test,consumed=true,blind/probability/independence/policy95goal전제는미충족으로설정한다.
CLI는기존판정을별도evidence.json으로투영하고gate.json/manifest.json/receipt.json을exclusive-create한다.
재실행은입력/코드/산출물SHA를확인해재사용하며변조면거절한다.
입력의상태를거짓으로채워게이트를통과시키지않는다. 실제현재자료는정답1/수락1이지만통과하지않아야한다.
F에는결과·소스·검증근거·Gitbundle만추가하며이단계는MLflow에새성능/정답Dataset을게시하지않는다.
원래MLflowrun/부모/Issue/정답/봉인을바꾸지않는다. 향후독립자료가준비되면봉인/조건잠금시점과표본설계검사를연결한다.
