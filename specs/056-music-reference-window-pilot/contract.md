# 056 계약

## 순수 참조 규칙

`pipeline.reference_windows.fixed_reference_windows(duration_seconds)`는 유한한 길이>=30초를 받아
`((duration/3-10,duration/3+10),(2*duration/3-10,2*duration/3+10))`을 반환한다.
30초 미만은 고정식의 첫창 시작이 음수라 거절한다. clamp/검색/점수최적화는 없다.

`replace_reference_rows(raw, ids, replacements)`는 float32 유한2차원 양의norm 배열과 행별ID,
`Mapping[str, NDArray[float32]]`를 받아 복사본을 반환한다. 각 교체ID는 기존에 정확히2행,
교체shape는(2,동일dim)이어야 한다. 빈교체도 복사한다. ID수·행수·타곡 bytes를 바꾸지 않는다.
빈ID/중복교체는 Mapping구성 전에 source-plan에서 거절하고 미등록ID·형태·dtype·영norm·비유한값은 거절한다.

## 출처와 사전 잠금

`scripts/prepare_056.py`는 metadata-only discovery 후 별도새root를 만든다.
발견은 기존 YoutubeReviewStore.search를 사용하되 실제채택은 Music player의 ATV/private/live 검증을 통과해야 한다.
원본 HTTP/extractor 응답/시각/요청·실패를 보존한다. 기존 검수화면 catalog/addition에는 쓰지 않는다.
제목·아티스트는 원래 provider 같은trackID의 locale metadata/기존alias 근거와 Unicode정규화·공백·구두점만 비교한다.
Topic 접미사, 원문에명시된 괄호의 대체표기/feat credit의 차이는 출처별 근거를 적고 사람이 확인한 것으로 꾸미지 않는다.
제공자·앨범/원버전·길이차이도 근거에 남긴다. 허용길이차이는 max(3초,원래 metadata길이의2%)다.
live/remix/cover/instrumental/다른버전/다른가수/불분명음원은 보류하며 최상위 검색결과를 무조건 채택하지 않는다.
동일녹음의 재발매는 동일제공자/원버전/길이 근거를 남기며 내용청취로 확인했다는 주장은 하지 않는다.
선정은 score를 읽지 않고 metadata만으로 수행한다. 지정6곡과 성공대조2곡의 역할은 변경하지 않는다.
decision·source-plan·고정식·model/official code·query12·라벨·기존810참조·실행/평가코드 SHA를 추론 전에 묶는다.
prepare는출처/기존입력/선정코드를먼저잠그며, 비교기를합성벡터로구현한뒤 실행기가execution-lock에
실행·평가코드까지추가해최초추론전에봉인한다. 실제음원추론은이두잠금이모두확인된경우만허용한다.
앨범끝의매체표기 `- EP`/`- Single`만제외하고비교하며, locale제목두개를명시적으로병기한문자열은
동일trackID의두제목을순서대로이어붙인정규화값과같아야한다. feat를임의삭제하거나번역하지않는다.
기존054/055 파일은 읽기만 하며 새root의 inputs/provenance에 복사한다. 잠금 이후 변조는 거절한다.

## 실행과 비교

`scripts/embed_056.py --root ... --limit 1`은 한곡/명령 단위로 재개 가능하다.
공식 Music source의 고정창 두개만 임시다운로드·22050Hz mono decode하고 기존 raw_045_adapter를 사용한다.
float32/seed33/batch1/동일checkpoint를 유지한다. 다운로드/decoded SHA·실제길이·창·GPU/패키지/시간·경고/실패를 기록한다.
완료/실패 후 임시오디오를 삭제한다. 실패시 다른영상/창을 자동대입하지 않는다.
확인·완료된 곡의12행 이하만 새810개 참조파일에서 교체하고 기존399곡 이상을 byte동일하게 유지한다.
재개는 완료part의SHA/형태/잠금 일치를 확인하고 추론을 생략한다.

`scripts/evaluate_056.py`는054 query12를 그대로 읽으며 새query추론은0이다.
strict known7와 metadata known8를 그대로 비교하고 raw(제곱거리/1024)/cosine의 곡별최고 창 순위를 구한다.
기존조건은054 저장결과와 일치해야 한다. 각조건의 전체405순위/top5/known top1·top5,
원래cosine0.6362808346748352·054고정raw1.0432654102842878/cosine0.7248935699462891,
새로보정한95%점정밀도 정책, source_holdout 결과와 각case 회귀를 보존한다.
같은라벨로 고른threshold는 재보정표시한다. raw정책을cosine에 적용하지 않는다.
항상 exploratory_development=true, independent_evaluation=false, service_approved=false, model_training=false.
전체SEG·다른performer/운영표본·95%통계검증을 했다고 표시하지 않는다.

## 추적과 보존

`scripts/log_056.py`는054 Dataset을 읽기참조하는 별도 MLflow child조건run/Trace/Issue를 생성한다.
원래dataset/정답/부모run·Trace·Issue는 덮어쓰지 않는다. 동일receipt 재게시는 새run0이다.
E의 모든근거/오류·F SHA파일·온라인SQLite integrity·이전backupchain·repository bundle을 확인한다.
음원 오디오는 E/F/git/MLflow에 보관하지 않는다. 새데이터/모델이 더필요하면 구체적 후속조건으로 제안한다.
