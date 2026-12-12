# 060 새 참조의 개발 보정후보와 방송인별 안정성 분석

기존24개를개발자료로재사용했다. **원문strict/pooled가주후보**이며metadata는보조진단이다.
주후보는θ0.909628212·채움1/12이고,metadata보조후보는θ0.581572831·채움9/13이다.
metadata host분리정밀도는9/11(81.8%)이며목표95%를검증하지못했다. 어떤후보도서비스에적용하지않았다.

| 해석 / 코호트 | 보정 후보 θ | 정답 채움 | 수락 정밀도 | host분리 정밀도 | host분리 채움 |
|---|---:|---:|---:|---:|---:|
| strict / pooled | 0.909628212 | 1/12 (8.3%) | 1/1 (100.0%) | 6/9 (66.7%) | 6/12 (50.0%) |
| strict / prior054 | 0.909628212 | 1/7 (14.3%) | 1/1 (100.0%) | 단일host·해석불가 | 단일host·해석불가 |
| strict / fresh058 | 0.504787147 | 4/5 (80.0%) | 4/4 (100.0%) | 3/3 (100.0%) | 3/5 (60.0%) |
| metadata / pooled | 0.581572831 | 9/13 (69.2%) | 9/9 (100.0%) | 9/11 (81.8%) | 9/13 (69.2%) |
| metadata / prior054 | 0.600787282 | 6/8 (75.0%) | 6/6 (100.0%) | 단일host·해석불가 | 단일host·해석불가 |
| metadata / fresh058 | 0.504787147 | 4/5 (80.0%) | 4/4 (100.0%) | 3/3 (100.0%) | 3/5 (60.0%) |

위수치는같은개발자료에서임계값을맞춘경험적보정/host재분리진단이다.
관측95%목표의후보를골랐다는사실과독립정밀도95%입증은다르다.
단일host인prior054의분리결과0은학습host가비어생긴기계적결과로일반화성능으로해석하지않는다.

## 계산 조건

- 059의참조405ID/810행·3곡Music교체/기존402곡을유지했다.
  참조SHA `96b578dea5964b4e4d4a4de96d694a94c300cb185b5ad7b4015f5e68e5a39077`. model-plan은특징출처이며checkpoint를로드하지않았다.
- 054의12개+058의12개는case/video가겹치지않으며모두이미소비한자료다.
  원래split/seal/제목/가수/strict와기존metadata해석을그대로동결했다.
  strict known12/outside5/talk7,metadata known13/outside4/talk7이다. 새정답0/원문수정0이다.
- 유람3영상은1host로묶고고세구/아이네와함께3개metadata host그룹으로분리했다.
  train/held host와case의겹침0이다. host는packet의채널주인표기이며모든구간의실제가창자음성을확정한것이아니다.
- calibration_frontier의목표관측정밀도0.95와기존우선순위correct/-wrong/strictness를사전에고정했다.
  원문주후보를사후더좋은metadata/fresh-only뷰로바꾸지않았다. raw는순위·조건부지배진단이다.
- 동일참조로기존24query를재순위화했다. 059의fresh12개전체405곡순위·점수재현오차raw0/cosine0.
  새모델/오디오/참조/query추론/모델학습0이다. 임계값보정은이번개발실험에서실제로수행했으며명시적으로기록했다.
- 기존θ0.6007872819900513에서pooled strict는정답6/7(85.7%)·채움6/12,
  pooled metadata는정답7/7·채움7/13이다. 이고정결과와새보정후보를구분했다.
- fresh-only보정의채움4/5(80%)를전체/주후보성과로내세우지않았다.
  같은2host재분리채움은3/5(60%)다. metadata pooled보정9/9도host재분리9/11과함께보고한다.
- raw거리낮음/cosine높음/1·2위margin높음의지배사례를각뷰/코호트에남겼다.
  이는이특징들로만이루어진단조정책의조건부진단이며새학습모델의절대한계라고부르지않는다.

## 선택이 필요한 라벨 해석

원래 `266fygHp5k4:3`,6457–6477초의직접청취기록은 `踊り子 / vaundy`,target=out_of_catalog다.
카탈로그는 `it1714599984 / odoriko / VAUNDY`이며,
기존054가추론전에동결한동일provider ID1714599984의metadata는 `踊り子 / Vaundy / replica`다.
이정확ID연결은새모델점수로만든매핑이아니다. 원래판정은바꾸지않고두해석을모두저장했다.

060은두해석에따른후보차이와이1개사례의제안을만드는스펙이다.
사용자에게새보정용해석의정확ID자동연결정책을질문했고,답변전에는주후보/원문을변경하지않는다.
`review-proposal.json`은모델예측/점수를포함하지않는제안이며새정답/봉인이아니다.
직접검수를선택할경우에만해당구간의화면을후속스펙에서준비한다. 기존12개/62개전체재검수는필요없다.

## 기록과 복원

- [MLflow run](http://127.0.0.1:5050/#/experiments/1/runs/543c1803e70d4b8995c28d78544137e5) / ranking Trace24+요약1/Issue1.
- sourceDataset: `{"prior054": "d-377d0ddd36eb4d84833ecbc040886fe0", "fresh058": "d-7618fc64d8a84d4fac4e17985305e3a6"}`. 두기존정답Dataset의원문expectations를보존했고새Dataset0이다.
- 기존11run/7Dataset/7Issue·원본2039/보호199SHA불변·재게시추가run/Dataset0.
  Dataset4테이블동일: `{"datasets": {"before": 4, "after": 4}, "evaluation_datasets": {"before": 22, "after": 22}, "evaluation_dataset_records": {"before": 367, "after": 367}, "evaluation_dataset_tags": {"before": 299, "after": 299}}`.
- F `F:\TrackSync\experiment-backups\20261124-213655-060` / 186SHA·SQLiteintegrityok/34전체runs.
  이전059/058/모델·원본계보에연결했다. 최종bundle/코드/검증보고E-F복사SHA는close receipt에기록한다.
- service_approved/independent_evaluation=false,새독립test소비0,원문수정0/새human label0.
  UI/API/제품DB/프론트/020·021은변경하지않았다.
