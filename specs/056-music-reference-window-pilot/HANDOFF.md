# 056 재개 경계

사용자가선택한공식Music6곡·고정1/3/2/3·2벡터예산실험을완료했다. 새query/추가검수/학습은없다.
결과는REPORT.md와E:/TrackSync/experiments/review-056/comparison.json에있다.

metadata known8 기준 top1 6→7,기존cosine0.6362808347 채움4→5,
재보정cosine0.6007872820 채움6/8·수락정답6/6,source분리5/8·수락정답5/5다.
raw source분리정밀도4/5와대조곡Candy/RUDE 점수하락도함께보존했다.
원래strict7의outside선언과054에서query전고정된metadata연결8을모두유지한다.

## 반드시 유지

- 기존054/055·검수원본052·보호199·405ID/기존810참조·checkpoint/라벨/threshold를고치지않는다.
- manifest/execution-lock의코드·source-plan·query·part를수정하지않는다. 재실행은SHA확인후재사용만한다.
- 새Music참조는별도6곡조건이다. 전체405곡음원확대·다른창/모델/서비스연결은이실험에몰래섞지않는다.
- 같은보정자료의개선이며독립95%입증이아니다. 051게이트/020·021 보류를풀지않는다.
- metadata로확인한source이며직접청취로녹음동일성을확정했다고표시하지않는다.
- MLflow 새run4e8ad68a79a94a778f8ab96f6f5087e0의receipt/artifact SHA·이전7run/5Dataset/4Issue를유지한다.

## 다음 차례

새독립평가로넘기려면어느참조/threshold를고정할지와새방송/운영표본·독립성·검수범위를새SDD로명시한다.
추천후보는지금의6곡Music조건과cosine0.600787282를동결한**새방송독립파일럿**이다.
현재6/6·5/5만으로95%를달성했다고하지않고,선정에쓰인054 query12는새test로쓰지않는다.
기존033 cosine0.6362808347/preview조건은비교baseline으로유지한다.
이선택은새데이터/검수조건결정이므로AGENTS.md와specs/README.md의모델·데이터결정선행규칙을따른다.
지금052의12개를다시검수할필요는없다. 새사람청취가필요한준비가실제로끝난때만요청한다.
