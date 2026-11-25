# 066 고정 Music 참조 접근 실험

065의3source/6창·GTX1080 float32/seed33/batch1을고정해실제수집과추론을시도했다.

| 곡 | Music ATV | 실제 결과 | 참조 벡터 |
|---|---|---|---:|
| Dried Flower / Yuuri | weERytKD1Sc | Video unavailable; section0 수집 실패 | 0 |
| Last Goodbye / AKMU | G7TqsFwWTM0 | 고정2창 수집/추론 성공 | 2 |
| Phonecert / 10CM | txi3VEdStJ4 | 고정2창 수집/추론 성공 | 2 |

**2곡4벡터성공/1곡접근실패로원래408곡816행조건은미완료다.**
새완성index를만들거나기존8query의성능비교를실행하지않았다.
순위/정밀도/채움률은계산하지않으며부분성공을완성성능으로보고하지않는다.
실패source를묵시재시도하거나다른URL로대체하지않았다.

성공part는각(2,1024)float32/norm·19.5..20.05초/고정창·download/decodedSHA·feature+embedding시간을검증했다.
실패로그/metadata/모델load3회/실행코드/패키지·checkpoint/config/공식코드SHA를보존했다.
참조모델호출4/새참조벡터4,query추론/학습/새사람정답/임계값보정0,임시audio0이다.
원래405곡810행·8query/gold·θ0.5815728306770325는그대로다.

- [MLflow run](http://127.0.0.1:5050/#/experiments/1/runs/8bb19bb98e61432aa0681f7f3c2ce977) / 참조시도Trace3+요약1/Issue1. Trace시간은모델latency가아니다.
- Dataset0추가,부모17run/9Dataset/13Issue·원본2740/보호199SHA·기존Dataset행불변,재게시추가run/Dataset0.
- F `F:\TrackSync\experiment-backups\20261125-094950-066` / 114SHA·SQLite integrityok/40전체runs.
  성공4벡터/실패로그/미비교증거·065/모델복원계보를보존했다. 최종코드/보고/bundle은close receipt다.
- 목적성개발실험이며서비스95%/운영catalog/020·021/제품UI/API/DB변경은없다.

다음067은동일AppleID1534620183의원본single에대응하는다른공식Music ATV후보b7ewo5CIkM8을metadata부터검증한다.
이후가능하면별도복구조건에서이미성공한4벡터를byte단위로재사용하고실패곡2벡터만새로추론한다.
원래066조건/오류를보존하며대안은모델점수때문이아니라source접근실패로고른다.
후보Music/public/sameID/album/date/duration/원래2source불변을검증하기전에는교체하지않는다.
