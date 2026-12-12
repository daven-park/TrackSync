# 065 동일 ID 이중언어 Music 제목 보충 계약

첫엄격plan review-065는DryFlower/LastGoodbye 2개ready,폰서트1개held였다.
폰서트Music primary title은'폰서트 Phonecert'이며Apple ID1277571225의KR '폰서트'/US·JP 'Phonecert'를정확히붙인것이다.
앨범4.0·가수10cm·198초와같은ID locale197.504초는일치한다. 이발견은모델추론/점수관찰전이다.

기존prepare_065.py/contract/review-065·metadata응답은불변이다.
prepare_065_bilingual.py와review-065-bilingual에별도조건을만든다.
Music primary는동일trackID locale의제목1개또는서로다른2개제목의정확결합(normalized)을허용한다.
추가단어/live/remix/cover/다른가수·다른ID·앨범/길이불일치는여전히거절한다. 원래Music primary title을rewrite하지않는다.
raw Music response/양쪽locale/동일ID/원래strictplan SHA와새producer/보충계약SHA를동결한다.
기존strict2/held1을사후덮어쓰지않는다. 새metadata조건의기대3ready·408/816계획은추론성능이아니다.
