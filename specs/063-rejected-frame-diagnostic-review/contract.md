# 063 계약

root E:/TrackSync/experiments/review-063. source는동결062다.
MLflow062게시manifest/inference-receipt/frame/condition/results SHA와47성공/수락0·4채널을검증한다.
source별 score내림차순/identity오름차순의최고거절1개를선택하고나머지에서
Random('63:control:'+video_id).choice로1개를선택한다. Random('63:display-order')로최종8개순서를섞는다.
최고점4/무작위4·source각2개·중복0이다. 사람정답/공개곡명으로뽑거나불리한사례를제거하지않는다.
이미점수를본자료에서의목적성개발진단이며무작위독립정밀도평가가아니다. 전체47개/이전결과는유지한다.

prepare_063.py의 select_cases(results), prepare(root), validate(root)는동결입력과producer/contractSHA를확인한다.
선정8개원시query벡터/condition·405곡/810참조·model-plan/provider-plan/catalog packet을복사한다.
private/selection.json에선정사유·원래score/ranking·원본파일SHA를분리보존한다. 모델을로드하지않는다.
ReviewPacket chapter는일반 '새 방송 청취 N'이며 assigned_split=calibration/role=posthoc_diagnostic다.
video.title에는 '직접 가창은 노래를 부름, 재생 음원은 배경음악' 안내를표시한다. 원래곡hint/예측/점수는API에없다.
provider alias검색은동결same-ID metadata만사용한다. 원래검수/과거Dataset을고치지않는다.

review_062_server.py를 --root review-063 --port8773으로재사용한다.
protocol에recognition_scored=true/predictions_exposed_to_reviewer=false·sourceQuery재사용8·새추론0을기록한다.
입력검증/미청취·예측노출·불완전봉인거절/버전된truthfulseal을그대로쓴다.
사람청취전판정을대신저장하거나봉인하지않는다. 합성검증은격리fixture에서만한다.

log_063.py는개발진단준비run·검수전Dataset8행/빈expectations·preparationTrace8+요약·Issue1을만든다.
independent_evaluation/service_approved=false,새모델추론/새human labels0이다.
부모14run/7Dataset/10Issue·원본/보호199 불변·재게시추가run/Dataset0을확인한다.
E/F onlineSQLite integrity·artifact SHA·062모델/원본복원계보와최종gitbundle을남긴다.
검수UI를확인해연결이정상이고reviewed0/8일때만사용자에게청취를요청한다.
