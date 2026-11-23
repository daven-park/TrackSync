# 045 계약

## 파생 라벨

`pipeline/blind_pilot.py`: frozen/extra forbid DTO, `ResolvedKind` known/unknown/non_singing/unresolved/ambiguous.
`resolve_identity(span:ReviewSpan,catalog:Sequence[CatalogEntry])->ResolvedIdentity(kind,song_id,candidates,source_target,evidence)`.
declared catalog ID는존재검증, outside는NFKC/casefold/공백·구두점제거후유일제목+가수일치일때만known으로연결한다.
동일제목다른가수·부분일치·번역/feat/version제거는불허한다. 다중일치는ambiguous로제외한다.
unknown은사용자의목록밖선언+엄격metadata미발견이며모든음악작품별칭의완전성을증명하지않는다.
미확정/ambiguous는정확도·거절분모에서제외한다. 원래ReviewDocument/expected_song_id/target를수정하지않는다.

## 거리와 pilot 규칙

`pipeline/raw_distance.py::raw_song_scores(q:NDArray[float32],r:NDArray[float32],ids:Sequence[str])->list[tuple[str,float]]`:
유한2D/비어있지않음/공통양의차원/ID수·비어있지않은문자열을검증한다. 계산은float64 CPU로정확도를유지한다.
`max(0,||q||²+||r||²-2q·r)/dim`의query/reference모든창min을song별min으로집계하며거리오름차순/tie ID순이다.
공식 nsqeuc와수학적으로같고GPU float32의bitwise동일성을주장하지않는다.

`blind_pilot.py::fit_raw_rule(positive_distances:Sequence[float],negative_distances:Sequence[float],positive_top1_correct:Sequence[bool])->PilotRule`:
유한비음수/positive수·correct수일치검증. 둘다있고모든known1위가맞으며max(pos)<min(neg)이면midpoint threshold.
그외threshold=None/reject_all=true/reason(no_positive/no_negative/known_rank_error/overlap).
positive/negative수와운영승인=false를기록한다. test를본추가조건선택·튜닝없음.
secondary는동일raw를L2정규화한cosine/기존threshold0.6362808346748352다. margin/CQT합의가없는거리단독진단이며043가드의대체성능이아니다.

## 파일과 실행

- `scripts/prepare_045.py`: default root E:/TrackSync/experiments/review-045.
  044 봉인SHA488c17040963b7456c0c675781013c6babea430363c2a181691f004b600dc426와packet을검증한다.
  calibration만파싱한다. test는opaque bytes복사·SHA검증만하고labels/통계/정답을열지않는다.
  405곡의이미정한itunes ID를KR→US미발견대체로lookup하고응답bytes/URL/status/time/hash를남긴다.
  ID없음/preview없음/다중ID는blocked reference로남기며다른곡으로대체하지않는다. reference계획은query추출전에동결한다.
  code/model/sourcefile SHA/protocol을manifest로보존하며재실행불일치거절. 원본044/042/033변경없음.
- `scripts/raw_045_adapter.py`: 공식Sony CLEWS DVI best를float32/CUDA/seed33로불러온다.
  033과같은librosa/ffmpeg전처리·20초/10초·공식short-input padding을쓴다. 반환은정규화전raw,raw norm을함께저장한다.
  공식code/checkpoint/config SHA와model load시간을기록한다. 기존033 adapter/모델소스수정없음.
- `scripts/embed_045.py --stage refs --limit 80 --max-seconds 480`: 각preview를temporary download/decode/embed/delete하고part별원본SHA/오류/elapsed를저장한다.
  완료한part는hash검증후재사용한다. 실패는삭제하지않고재시도는동일ID/동결URL만허용한다. 모든405곡완료전reference합치기/lock불가.
  `--stage queries --split calibration|test --limit 6`: 공개YouTube각20초를download-sections/정확cut으로취득해같은전처리후raw/norm을저장한다.
  query는원래packet창만사용한다. test query단계도configuration lock가없으면거절한다. source/decoded SHA·요청시각·실제길이·실패·삭제를기록한다.
- `scripts/evaluate_045.py --stage calibrate`: calibration6만평가하고위규칙으로configuration-lock.json 생성.
  reference/query/label/code/protocolSHA·파생매핑·두거리·threshold·서비스승인=false를묶는다.
  `--stage test`: lock/모든SHA를검증한후에만test를파싱하고1회계산,결과/접근receipt를불변저장한다.
  이미있는결과는동일입력일때만재사용하며계산조건변경을거절한다. model/config/test를보고reference/song/threshold선택없음.
- `scripts/log_045.py`: 새로운calibration/test pilot run과별도선언기반Dataset,recorded_output Trace를기록한다.
  userdeclared/synthetic구분·원래target/파생mapping/미확정제외·independent_pilot_20s_scope를명시한다.
  044 준비Dataset의expectations를덮지않는다. 실제임베딩시간은별도측정값이며게시trace시간을추론시간으로표시하지않는다.

## 해석과 멈출 지점

calibration은영상1개6창이며Oasis2창처럼같은곡이중복된다. 표본을독립곡수로부풀리지않는다.
서비스승인은항상보류하고pilot로만보고한다. 실제out-of-catalog/BGM/talk분모와unknown identity검증한계를명시한다.
필요한추가사람작업이있으면실제결과를근거로최소범위만요청한다.
원본/고정카탈로그·모델학습/서비스API/DB/UI를변경하지않는다. docs/ERD/공통REST변경없음.

공식근거: https://github.com/sony/clews/blob/main/models/clews.py · https://github.com/sony/clews/blob/main/lib/tensor_ops.py
