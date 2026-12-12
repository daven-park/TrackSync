# 047 계약

root E:/TrackSync/experiments/review-047, source E:/TrackSync/experiments/review-046,
calibration/reference/model source E:/TrackSync/experiments/review-045.
source seal `b658e1f50d5ada65971a1145cb8069b3ebcb5b5a6f56ba19fc38e6a0ebe53223`.
packet SHA `086eac64cae48758619ace9994cd835988391e9d13ef8c680a9a89d1d93e3325`.

## 동결

`scripts/prepare_047.py`: 원본046 packet/봉인manifest/split manifest/SHA검증.
test-review는읽기해석없이복사/streaming SHA만한다. 원본calibration은045의원래packet/라벨/parts를별도로참조한다.
reference.npz/reference-manifest/model-plan/reference-plan은원래405곡/raw bytes 그대로복사한다.
모델/코드/보정원본/parts와새봉인SHA를manifest files/external/source_seal로동결하고변조를거절한다.
공유prepare_045.verify_root/embedding-code검증형식을유지한다. 기존source들은수정하지않는다.

## 조건 잠금·추출·평가

`scripts/evaluate_047.py --stage calibrate|test`.
calibrate는045 evaluate_045.rows_for(calibration)의고정함수를재사용해cal6만재계산하고
기존045 calibration-results와전체rows/summary/rule이같은지검증한다. 별칭/버전처리/카탈로그/임계값을바꾸지않는다.
라벨/ID/순위/요약/규칙은정확히같아야하며부동소수점거리는atol1e-6/rtol1e-7으로대조한다.
그결과와입력/공유코드/047평가코드SHA를묶은새configuration-lock과별도lock receipt를쓴다.
기존045 lock을새test의조건잠금으로간주하지않는다. cal의원래packet/라벨SHA를유지한다.

`scripts/embed_045.py --root <047> --stage queries --split test --limit 5 --max-seconds 480`를기존GPU환경에서실행한다.
047의manifest/model-plan/protocol/lock을검증하고새packet의5창만추출한다.
기존Sony raw adapter(20초·10초,단일창호출,공식short-padding),raw/norm/source·decoded SHA/실패/삭제규칙은045와같다.
실제GPU/패키지/모델로드/창별시간/Opus경고등을보존하며따뜻한처리시간을서비스전체지연으로표시하지않는다.

test는047 lock·전체5개query/metadata SHA를검증한후처음으로새ReviewDocument를파싱한다.
새046원래packet SHA/직접청취·예측미열람/범위/ID를검증하고정답을다시쓰지않는다.
같은raw에서raw_song_scores와normalized cosine을계산하며evaluate_045.summarize를공유한다.
각row는원래라벨packet SHA/선언/파생매핑/전체405순위/top5/expected rank/정책수락을보존한다.
unknown은사람목록밖선언+엄격metadata미발견이며작품별칭완전성의증명이아니다.
미확정/ambiguous는정확도·거절분모에서제외하고known0/수락0은null로표시한다.
조건/코드/라벨/쿼리bytes가같은재실행은기존결과를검증·반환하고scoring_reexecuted=false다.
test-access/1회receipt·결과SHA를보존하고소비된test는재독립평가에쓸수없다.

## 기록·검증

`scripts/log_047.py`: 새run/새sealed-human-declared test Dataset5행과recorded_output Trace5개,
기존045보정Dataset6행의별도계보를기록하고046준비Dataset5행의빈expectations를변경하지않는다.
과거calibration을새독립자료로표현하지않고trace게시시간은실제추론시간이아니다.
실제원본/표본수/제외/전체순위/lock/실패/조건한계를아티팩트로남기고E/F SQLite온라인백업과Git bundle을검증한다.
준비된사람라벨이부족하거나성과가낮아도그대로기록한다. 서비스승인false/훈련false/전체SEG미평가를유지한다.
이전catalog/ReviewDocument/앱API/DB/UI/모델코드는바꾸지않으므로새도메인·ERD·프론트변경없음.

## 테스트 후 문자열 정체 확인

봉인입력의오타/발음기호차이와동결카탈로그·추론전선정단서의불일치가발견되면별도후속QA로기록한다.
이미결과를본시점의제안임을명시하고모델점수에맞춰정답으로승격하지않는다.
사람의의미확인이오기전에는proposal/pending이며원래봉인·정답·primary결과/분모·lock을변경하지않는다.
확인후에도post-test정정계보를별도로추가하며같은test의새독립성능으로표현하지않는다.
pending정체가포함된unknown수락은엄격문자열기준의집계이며실제곡오수락으로확정하지않는다.
