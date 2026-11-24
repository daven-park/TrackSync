# 055 방송 분리 안정성·신뢰도 한계

054의12개 저장점수/원래라벨·추론전metadata연결을 그대로 사용했다. 새GPU/오디오/라벨/참조/Dataset은0이다.

| 진단 | raw | cosine |
|---|---:|---:|
| 전체보정으로선택한정답채움 | 4/8 | 4/8 |
| 한방송전체를제외해학습한정책의제외방송정답채움 합계 | 3/8 | 3/8 |
| 제외방송수락 / 정답 | 3 / 3 | 3 / 3 |

각fold의학습source/case ID와평가source/case ID는겹치지않는다. 하지만모두같은performer·선정된보정12개를재사용했다.
이분리를독립운영test로표시하거나3/3을95%증거로사용하지않는다. source분리후채움이줄어드는안정성한계가있다.

두정답top1은확정오답후보보다raw거리/코사인/코사인1·2위차이가모두불리했다.

| 정답top1·거절됨 | 세특징에서모두더유리한오답선언기준case |
|---|---|
| 266fygHp5k4:3 — odoriko | 266fygHp5k4:1 — Magnetic의틀린1위, PH93NHumFXE:11 — 목록밖선언의1위 |
| LbxfFZDFmxg:4 — NO눈치 | 같은두case |

따라서 **이12개와선언기준에서**, raw가낮고cosine/margin이높을수록수락하는세특징단조규칙으로
오류없이채울수있는정답의상한은4개다. 현재단일threshold의4/8과같다.
모든가능한인식기/재랭커의한계나곡정체에대한증명이아니다. 목록밖선언은작품/버전부재의완전한확인이아니다.
원래strictknown7/metadata8을유지하며원본선언은수정하지않았다.

| 알려진곡 | 기존참조decode / 원곡metadata길이 | 길이비율 |
|---|---:|---:|
| NO눈치 | 29.976 / 219.2초 | 13.67% |
| odoriko | 29.976 / 229.3초 | 13.07% |
| Hmm-cheat | 29.976 / 183.8초 | 16.31% |
| Magnetic | 29.976 / 160.7초 | 18.65% |
| RUDE! | 29.976 / 200초 | 14.99% |
| Candy | 29.976 / 217.1초 | 13.81% |

각part의원래NPZ/metadata SHA와054전체참조의해당벡터가일치함을확인했다. 두창은preview내0~20초와
9.9755~29.9755초다. 이표는길이비율이며원곡의어느부분이거나query와얼마나겹치는지의증거가아니다.
정확한preview offset/오디오내용은확인못했고실패원인도확정하지않았다.

[MLflow 진단](http://127.0.0.1:5050/#/experiments/1/runs/10031fd7c75641cb9d82c1ba0b25e63c)
는054 Dataset `d-377d0ddd36eb4d84833ecbc040886fe0`을읽기참조한다. 새Dataset0/추론0,
fold Trace6+요약1/Issue `iss-860a064f37e54d33847e59668607e8de`를기록했다.
부모6run/5Dataset/3Issue와dataset관련4개DB테이블원문이054백업시점과동일했다.
기존보호199/054source80/052source63 파일불변,재게시시추가run0을확인했다.

E `E:/TrackSync/experiments/review-055`, 결과SHA `79ed9ef5166095ba89e6bd4d53ce04b4671e237b706b158408c704fded240ea8`.
F `F:/TrackSync/experiment-backups/20261124-143000-055`: 63파일SHA/SQLiteintegrity ok/DB전체29run.
원래054이전artifact/model/사람봉인계보를유지하고055 artifact와최신DB를증분보존했다.
최종소스/원문검증/보고/Gitbundle은E/F final-evidence에서검증한다.

합성검사첫fixture는후보가1개여서margin에필요한2위가없었다. 최소2후보조건을계약에명시해거절하게하고
유효한2곡의합성fixture로바꿔검증했다. 실제405곡/정답/점수는변경하지않았다. 긴문자열lint도실자료실행전에고쳤다.
태스크검증955 passed,3230Stmts/0Miss/636Branch/0BrPart/100%. 최종원문전체표는spec.md와.agent-reports/055.md에기록한다.

사용자는 NEXT_CONDITION.md의 **공식YouTubeMusic6곡 참조구간보강실험**을선택했다.
결정은 `E:/TrackSync/experiments/decisions/056-reference-window-pilot.json`에제안서SHA와함께보존했다.
다음056에서별도스펙/새조건으로진행하며현재추가사람청취/재봉인은필요없다. 모델학습/서비스승인은아직없다.
