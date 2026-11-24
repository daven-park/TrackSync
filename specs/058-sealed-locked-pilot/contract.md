# 058 계약

`scripts/prepare_058.py`는057 validate/BlindStore의읽기export를검증하며실제save/seal을호출하지않는다.
packet 1bf1c5c123edce4044e92f5bf9c440ccb4629609d8adf2ebf4c25afb266a2bf6,
seal bc15d1f7078b9c9f3fdc4f4f35864f4bcca17901737f44d4a01b762a89e05f14,
원래12×20초·단일검수자buschanny·직접청취/예측미열람·sealed review/packet/manifest/전체append기록의일치를확인한다.
source E:/TrackSync/experiments/review-057은읽기만하고새root E:/TrackSync/experiments/review-058에복사한다.
primary는선언그대로known/outside/non_singing/unresolved로분류한다. outside를곡명/점수에맞춰known으로고치지않는다.
catalog405/참조810·SHA065843a0…/같은model-plan·checkpoint를유지한다.
고정cosine threshold0.6007872819900513의057사전잠금SHA와새봉인/입력·코드SHA를잠근다.

`scripts/evaluate_058.py`의순수집계는기존threshold_summary/precision_validation/rank_metrics를사용한다.
선언라벨을그대로유지하고불명은분모에서제외하되수락수를별도로보존한다.
known top1/top5·정답수락/오답known/선언outside수락/비가창수락·known fill·가창전체대비채움·방송별을분리한다.
raw nsqeuc/1024와cosine의전체405곡순위를저장하되raw수락정책은없다. threshold피팅/창/곡재선정도없다.
051게이트는role=test/policy_locked_before_test=true/labels_blind_and_sealed=true이지만
probability_sampled=false/independence_attested=false를유지하고2source내반복·통계조건을검증한다.
최초평가는새test소비를별도receipt에명시하고재실행은SHA검사후결과를재사용한다.
원래057 protocol의consumed=false/미검수MLflow Dataset은역사기록으로변경하지않는다.

`scripts/run_058.py`는원래embed_045의queries/test경로를재사용한다.
재사용을위해packet의role을calibration으로바꾸지않고원래testpacket을유지한다.
기존embed_045의test query_items는configuration-lock을요구하므로,
057정책/058입력의SHA를configuration-lock에그대로연결한뒤test query추출만호출한다.
이lock은threshold를fit한새calibration이아니다. 원래test역할과입력을유지한다.
공식raw_adapter/기존추출코드의SHA를잠그고limit<=4/max_seconds<=480으로재개한다.
새query12개만추론하고model학습/새참조추론0이다. 임시오디오는성공/실패후지우며실패로그/decodedSHA·길이·norm/패키지를남긴다.
모든12parts완료후에만평가한다. 외부음원/창을실패에맞춰대체하지않는다.

`scripts/log_058.py`는새정답Dataset12·새run·case Trace12+요약/Issue를만든다.
실제추론이끝난후기록한Trace임을명시하며trace게시시간을inference지연시간으로표시하지않는다.
057미검수Dataset12의빈expectations와부모9run/6Dataset/5Issue를보존한다.
같은게시receipt는새run/Dataset0이며source원본/보호199/E·F·온라인SQLite·기존모델계보/bundle을확인한다.
서비스승인은항상false,독립95%검증의통과로꾸미지않는다. 새사람판정/모델데이터가필요하면구체적후속조건으로남긴다.
