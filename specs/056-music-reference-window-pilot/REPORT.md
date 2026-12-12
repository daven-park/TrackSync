# 056 공식 Music 참조 구간 비교

공식 Music 6곡의 1/3·2/3 중심20초를 별도 조건에서 비교했다. 모델학습 없이 참조12벡터만 새로 추출했다.
metadata로 정체를 연결한 known8개에서 top1은6/8→7/8, 기존cosine정책의 정답채움은4/8→5/8이다.
Candy·RUDE!의 점수회귀와 raw 방송분리 오수락도 있었다. 기존baseline을 유지하며 새조건을 서비스에 반영하지 않았다.

## 같은 자료에서의 수치

known8개는6곡/Candy2·NO눈치2를 포함한다. 전체12창은3방송·동일performer의 보정자료다.
정밀도는 정답수락/선언기준수락, 채움은 정답수락/known8이다. 검색top1과 채움은 서로 다른 지표다.

| 조건/지표 | 기존preview | 새Music | 해석 |
|---|---:|---:|---|
| raw/cosine top1 | 6/8 (75%) | 7/8 (87.5%) | 두거리 모두 같음 |
| raw/cosine top5 | 7/8 (87.5%) | 8/8 (100%) | 모델선택·서비스정밀도 지표 아님 |
| 기존cosine ≥0.6362808347, 정답채움 | 4/8 (50%) | 5/8 (62.5%) | 수락정답4/4→5/5, 임계값 변경없음 |
| 054 cosine ≥0.7248935699, 정답채움 | 4/8 (50%) | 2/8 (25%) | 수락정답4/4→2/2, 대조곡의 점수하락 |
| 054 raw ≤1.0432654103, 정답채움 | 4/8 (50%) | 2/8 (25%) | raw/cosine 정책을 섞지 않음 |
| raw 재보정 정답채움 | 4/8 (50%) | 5/8 (62.5%) | 새threshold1.2955186152, 같은라벨로 선택 |
| cosine 재보정 정답채움 | 4/8 (50%) | 6/8 (75%) | 새threshold0.6007872820, 수락정답6/6 |
| 방송분리 raw 정답채움 | 3/8 (37.5%) | 4/8 (50%) | 새수락정답4/5=80%, 선언기준 오수락1 |
| 방송분리 cosine 정답채움 | 3/8 (37.5%) | 5/8 (62.5%) | 수락정답3/3→5/5, 여전히 보정재사용 |

원래 선언을 그대로 세는 strict known7도 comparison.json에 모두 남겼다. 새Music top1은6/7,top5는7/7이다.
054고정정책은 strict정답1/7·수락1/2,재보정은1/7·수락1/1,방송분리raw1/7·수락1/3,
cosine1/7·수락1/2다. strict에서는 원래out_of_catalog라고 입력된odoriko를 outside로 세기 때문이다.
metadata연결은054에서 **query추론 전에** 같은provider trackID/원문제목·가수로 고정한 것을 그대로 썼다.
056에서 라벨을 바꾸거나 잘맞는 기준만 새로 만든 것이 아니다.

## 각 구간의 변화

| case / 곡 | raw 정답순위 전→후 | cosine 정답순위 전→후 | cosine top1 점수 전→후 |
|---|---:|---:|---:|
| 266fygHp5k4:0 Candy | 1→1 | 1→1 | 0.739159→0.676941 |
| 266fygHp5k4:1 Magnetic | 3→2 | 4→2 | 오답Skrr 0.578966→0.578966 |
| 266fygHp5k4:3 odoriko | 1→1 | 1→1 | 0.543313→0.870534 |
| LbxfFZDFmxg:4 NO눈치 약한창 | 1→1 | 1→1 | 0.463784→0.534041 |
| LbxfFZDFmxg:5 Hmm-cheat | 15→1 | 10→1 | 오답Whiplash0.419632→정답0.600787 |
| LbxfFZDFmxg:7 NO눈치 강한창 | 1→1 | 1→1 | 0.902542→0.909628 |
| PH93NHumFXE:8 Candy | 1→1 | 1→1 | 0.855390→0.658020 |
| PH93NHumFXE:9 RUDE! | 1→1 | 1→1 | 0.724894→0.711851 |

토크3창과선언outside1창의top1/점수는 그대로다. outside창의cosine top1은사랑한만큼/팀0.579715로남는다.
Magnetic은 여전히오답이1위다. 약한NO눈치는1위는맞아도점수가낮다.
새cosine재보정6/6은 이두실패를 숨기지 않는다. 낮은threshold를고르면오수락과채움이함께변한다.
cosine점수는정답확률이 아니다.

## 출처와 고정 창

| canonical ID / 곡 | Music audio | 길이 / 원래metadata | 고정참조창(초) |
|---|---|---:|---|
| it1734500896 Magnetic | [ILLIT](https://music.youtube.com/watch?v=HBqH4uJS0PU) | 161/160.7 | 43.6667–63.6667 /97.3333–117.3333 |
| it1715640928 Hmm-cheat | [Crush](https://music.youtube.com/watch?v=nM0yoB4usQ8) | 184/183.8 | 51.3333–71.3333 /112.6667–132.6667 |
| it1714599984 odoriko | [Vaundy](https://music.youtube.com/watch?v=-m-crWZHLi0) | 229/229.3 | 66.3333–86.3333 /142.6667–162.6667 |
| it1527236998 NO눈치 | [Sam Kim](https://music.youtube.com/watch?v=RpxwB9wirYo) | 219/219.2 | 63–83 /136–156 |
| s018 Candy | [NCT DREAM](https://music.youtube.com/watch?v=3vohWSgTcNw) | 217/217.1 | 62.3333–82.3333 /134.6667–154.6667 |
| it1875146815 RUDE! | [Hearts2Hearts](https://music.youtube.com/watch?v=Q4AE3ub4nBM) | 200/200 | 56.6667–76.6667 /123.3333–143.3333 |

모두 Music player ATV·공개/비live와 배포 metadata/같은앨범·버전/길이 허용차이를 검증했다.
같은iTunes trackID의US/KR응답으로언어표기를대조했다. NO눈치의영문/국문·feat병기를보존했고임의번역하지않았다.
앨범끝 EP/Single 매체표기만 제외했다. 음원내용을직접청취해녹음동일성을확정한것은아니다.
Music검색/YouTube검색이원본오디오를놓친경우외부web에서candidate ID만찾은후Music/player·extractor를재검증했다.
일반MV·리믹스·라이브·커버는대체하지않았다. 검색누락은현재서비스검색의별도한계로남겼다.
발견원문/응답SHA/제외후보·검색실패·출처판정·시각은실험입력과source-discovery-notes.json에보존했다.

## 조건과 한계

- E:/TrackSync/experiments/review-056. 원본054/055·catalog405 IDs·810행·checkpoint는 유지했다.
  별도references.npz에서6곡12행만교체했고399곡798행은byte동일하다.
- GTX1080/동일CLEWS DVI best·float32/seed33/batch1. 4개의bounded명령으로6곡/12벡터·실패0.
  query12개·기존라벨재사용,새query추론/사람검수/모델학습0. 임시오디오잔존0.
- decoded12개모두19.993015873초/서로다른SHA,shape(2,1024)float32·유한양의norm.
  Opus시작패킷경고12개를삭제하지않고남겼다. 길이/출력검사통과가내용동일성의청취증명은아니다.
- 6곡선정은실패/성공을이미본사후선정이다. 각곡의source·창은metadata/공식으로먼저고정했고
  새query유사도에맞춰source/구간을재선정하지않았다. checkpoint/라벨수정·실패결과제거없음.
- source-plan/입력잠금→비교기검증→실행·평가코드잠금→참조추론→비교순서다.
  기존405전체순위/점수는동일실행환경에서차이0으로재현했다. 재실행은추론/점수계산을생략하고변조를거절했다.
- 창뿐아니라참조플랫폼·codec/재생길이metadata도같이바뀌었다. preview원곡offset도미확인이다.
  참조구간하나만실패원인이라고확정하지않는다. 전체405곡/다른performer/운영SEG로일반화하지않는다.
- 새cosine재보정0.600787282는향후검증후보일뿐서비스정책이아니다.
  방송분리도같은3방송/performer와사후선택참조를재사용하므로독립test나95%통계입증이아니다.

## 기록과 복원

[MLflow 실행](http://127.0.0.1:5050/#/experiments/1/runs/4e8ad68a79a94a778f8ab96f6f5087e0).
기존054 Dataset d-377d0ddd36eb4d84833ecbc040886fe0를읽기참조한다. 새Dataset0/참조Trace6+비교Trace1,
Issue iss-a0cb473d6a964dde8a352e701ba28993. 모델학습이나실시간query추론Trace로표시하지않았다.
입력manifest4292cb82…/execution-lock e1c387a8…/comparison62cddb3e…/새references065843a0….
모든전체SHA는E receipt와F backup manifest에서확인한다. F backup/최종bundle·검증수치는 .agent-reports/056.md에보존한다.
기존7run/5Dataset/4Issue 및부모복원계보를보호한다. 020/021·기존서비스threshold/index는변경하지않는다.

F:/TrackSync/experiment-backups/20261124-151508-056에1132파일SHA와온라인SQLite integrity=ok/전체30run을확인했다.
Dataset관련4DB테이블은055백업과원문동일하다(20evaluation datasets/343records/270tags).
native재게시추가run0/새Dataset0,기존052·054·055의171파일과보호199파일불변을확인했다.
복원은055이전모델/원본계보위에056증분과최신DB를올린다. 현재로컬절대경로가남아있어다른서버경로에서의복원은별도이전설정이필요하다.
최종고정7단계/100%커버리지·커밋·bundle은종료보고서에추가한다.
