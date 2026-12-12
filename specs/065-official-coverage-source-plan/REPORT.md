# 065 공식 Music 카탈로그 보강 사전계획

사람이들은3곡의공식Music ATV와Apple동일ID locale/앨범/길이를점수와분리해확인했다.
기존405곡에는3개providerID가없어,별도408곡/816참조의개발조건을계획했다. 아직새embedding은0이다.

| 사람 원문 | Apple track ID | 공식 Music ATV | 길이 | 사전 고정 참조 창 |
|---|---:|---|---:|---|
| dry flower / yuuri | 1534620183 | weERytKD1Sc | 286초 | fixed_reference_windows 20초×2 |
| 오랜날 오랜밤 / 악뮤 | 1191276302 | G7TqsFwWTM0 | 284초 | fixed_reference_windows 20초×2 |
| 폰서트 / 10cm | 1277571225 | txi3VEdStJ4 | 198초 | fixed_reference_windows 20초×2 |

Dry Flower는동일ID의Apple영문Dried Flower/일문ドライフラワー로연결된다.
영·일명대응은[공식원곡표기](https://www.universal-music.co.jp/enhypen/news/2023-03-19/)도참고했다.
음원은이협업커버를쓰지않으며Yuuri의Music ATV weERytKD1Sc로고정했다.
Last Goodbye의KR/US제목/앨범차이도동일Apple ID로확인했다.

## 엄격 계획과 별도 이중언어 조건

첫review-065는2ready/폰서트1held,407곡814행계획이었다.
Music primary title '폰서트 Phonecert'가단일locale제목과정확일치하지않았기때문이다.
동일ID1277571225의KR '폰서트'와US/JP 'Phonecert'를정확히붙인것으로확인해,
보충계약/별도producer/review-065-bilingual에3ready·408/816조건을잠갔다.
첫strict계획58파일/실패관찰로그·원래응답/코드는그대로보존했다.
동일ID두제목정확결합만허용하며추가단어/커버/라이브/다른가수/다른ID·album/duration불일치는거절한다.
이결정은새reference embedding/점수를보기전이며사람정답을수정하지않는다.

## 접근 상태와 후속 실행

**metadata ready는오디오수집성공이아니다.** Music player 비로그인응답은3개모두UNPLAYABLE이며,
Dry Flower는Video unavailable,나머지2개는Music Premium필요응답이다. 원문status/reason을sourceplan에남겼다.
기존056/059도같은Music player응답과공개ATV metadata를구분했다.
동일Music공식ATV의music_url로표준무인증수집을시도하는기존조건을유지한다.
인증우회나일반YouTube다른영상/커버대체는없다. 실제공개audio접근/추론성공여부는066에서확인하며실패는보류한다.

- 기존405곡/810벡터·base SHA96b578dea5964b4e4d4a4de96d694a94c300cb185b5ad7b4015f5e68e5a39077를유지했다.
- θ0.5815728306770325·기존모델계획을유지했다. 새모델/query/ref추론·학습·사람정답·운영catalog변경0이다.
- 공식Music ATV/유통description·samechannel/not_live/public extractor·동일ID locale·album/duration차이max(3초,2%)를검증했다.
- [MLflow run](http://127.0.0.1:5050/#/experiments/1/runs/c7688b82429c48279d321b97ff2181b6) / qualificationTrace3+요약1/Issue1,새Dataset0.
- 부모16run/9Dataset/12Issue·원본2563/보호199/strict58 SHA불변·기존Dataset행동일·재게시추가0.
- F `F:\TrackSync\experiment-backups\20261125-092759-065` / 255SHA·SQLite integrityok/39runs.
  strict/새plan·원본metadata와064/모델복원계보를보존했다. 최종bundle/보고/코드는close receipt.
- 후속066은새3곡6벡터만GTX1080으로추론하고기존8개에사후개발비교한다.
  카탈로그범위/분모변화를모델학습성과/독립95%로표시하지않는다. 020/021·제품UI/API/DB는보류다.
