# 060 계약

root는 `E:/TrackSync/experiments/review-060`, source059는 `review-059-recovered`다.
참조SHA는 `96b578dea5964b4e4d4a4de96d694a94c300cb185b5ad7b4015f5e68e5a39077`로고정한다.
059의3Music곡+기존402곡·405ID/810행을유지한다. 새ref/model/query추론은없다.

`scripts/prepare_060.py`는공개완료receipt/원래sealed원문·metadata해석·query와새참조의SHA를검증해선택입력만복사한다.
과거전체스냅샷은059/기존백업계보에있으며동일한중첩트리를다시복제하지않는다.
054의12개/058의12개case ID는서로달라야한다. catalog songID/providerID도같아야한다.
원래split/label/strict_resolved/resolved는그대로보존하며새root role은posthoc_exploratory_development다.
model-plan은특징벡터의출처이며이작업에서checkpoint를로드하지않는다.
고정query/참조·modelplan·기존receipt/분석코드/목표/그룹표를명시하고첫계산전에analysis lock을만든다.

host그룹은유람(266fygHp5k4,LbxfFZDFmxg,PH93NHumFXE),고세구(t50EBm8giwk),아이네(U4OU2POzsdA)다.
frozen packet의video title/ID를근거로묶고원래video ID도보존한다. host는실제가창자음성확정이아니다.

`scripts/evaluate_060.py`는동일score_rows로24개를계산하고기존059의fresh12개순서/점수를raw1e-10/cosine2e-6이내로재현한다.
strict는각원래strict_resolved,metadata는기존054의동결된resolved와058원래resolved를쓴다.
새alias검색/정답재작성/새metadata매핑은없다. primary=strict/pooled이며두뷰의pooled/prior054/fresh058를항상출력한다.

각뷰/코호트에서기존cosine≥0.6007872819900513 고정결과·순위·frontier·3host중해당그룹holdout을저장한다.
frontier목표는관측정밀도0.95이며기존우선순위(correct,-wrong,strictness)를그대로쓴다.
eligible이없으면reject-all(None)이며수락0의정밀도는null이다. 경험적95%후보는통계적95%보장이아니다.
raw는순위/지배진단만하고수락정책을새로고르지않는다.
source_holdout의source_id는host로대체하되original video/case ID를보존하고train/held host가겹치면실패한다.
calibration_frontier/source_holdout/confidence_dominators의기존순수함수를사용한다.
지배진단은raw낮음/cosine높음/1·2위margin높음의조건부진단이며새분류기/학습은아니다.

원문과metadata가다른사례를따로보존한다. metadata후보가strict보다더많은정답을수락하며임계값도다르면
membership_decision_needed=true로해당충돌사례의검수제안을만든다. 이것이정답변경/독립봉인은아니다.
제안에는원래청취기록·제목/가수·제공자ID/동결alias근거와시간만담고모델예측/점수는노출하지않는다.
새독립test의추론/통계승인·현재서비스정책승인은실행하지않는다. 모든결과service_approved/independent_evaluation=false다.
입력/코드/출력SHAreceipt를재검사해재사용하며변조를거절한다.

`scripts/log_060.py`는새개발run과24개recorded-ranking Trace·요약/Issue를기록하고
054·058의정답Dataset을각각source_dataset으로연결한다. 새Dataset/새정답은0이며기존11run/7Dataset/7Issue를보존한다.
원문/metadata차이/주후보·보조뷰/그룹차이를함께저장하고실측하지않은모델지연시간/정확도를만들지않는다.
재게시추가run/Dataset0·기존원본/보호199SHA·F/SQLite/원래모델계보·최종bundle/코드/문서를확인한다.
