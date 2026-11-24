# 061 계약

root는 `E:/TrackSync/experiments/review-061`,source는review-060이다.
동일ID규칙의사용자원문/결정SHA를input에복사하고기존proposal/060/054/058을수정하지않는다.
제공자namespace는현재Apple/iTunes trackId이며다른제공자의문자열ID와혼합하지않는다.

`scripts/derive_061.py`는060verify/게시결과SHA·사용자accepted결정을검증한다.
060에동결된catalog/provider-plan의song ID와trackId가모두일치해야한다.
`resolve_calibration_identity`의기존완전일치규칙과ReviewSpan/CatalogEntry/ReviewSearchAlias를재사용한다.
alias는검증한provider title/artist와동일ID의catalog title/artist로만구성한다.
원래singing/out_of_catalog·strict unknown인모든사례에같은규칙을적용한다.
유일한known만새resolved로연결한다. 모호/미일치/미확정/토크는원래strict를유지하고이유를기록한다.
기존declared catalog ID도그대로다룬다. 부분문자/발음유사/번역/예측점수로매핑하지않는다.

원문original_span/strict_resolved/기존metadata_identity와모든raw/cosine ranking은그대로보존한다.
새resolved는파생해석이며새human label이아니다. expected rank는같은ranking에서파생ID의위치만계산한다.
연결기록은providerID·원래/파생identity·동결alias/결정SHA를포함한다.
기존학습된모델/405ID·810참조를유지한다. 모델checkpoint를로드하지않는다.

`scripts/evaluate_061.py`는060analyze로원래views/주후보를재현한다.
파생resolved를사용한pooled/prior054/fresh058를cohort_summary로계산한다.
새주기준은provider_id_derived/pooled이며target0.95·correct/-wrong/strictness규칙은같다.
원래strict/metadata를사후수정하지않고기준/분모/threshold변경을모델개선과구분한다.
source host그룹은같은3개이며독립성attestation이아니다.

계산전에입력/코드SHA를잠근다. 선택후보/참조SHA/model-planSHA/거리cosine/창20초/target95·개발source목록을
validation-condition.json에고정하며service_approved/independent_evaluation=false다.
threshold=None이면후보없음을명시하고새자료준비를진행하지않는다.
독립95%검증은새미사용자료·별도표본설계/라벨이필요하다. 060의민감도결과선택후진행한개발결정임을명시한다.
receipt는파생/분석/검증조건SHA를검증해재사용하고변조를거절한다.

`scripts/log_061.py`는파생연결결정·보정/검증조건의recorded Trace와Issue를남기고054/058정답Dataset을참조한다.
새Dataset/새사람정답/새모델추론0,원래Dataset expectations는유지한다.
기존12run/7Dataset/8Issue·원본/보호199/E-F/온라인SQLite/모델계보·최종git bundle을확인한다.
반복게시추가run/Dataset0이며서비스정책적용/020·021자동구현을하지않는다.
