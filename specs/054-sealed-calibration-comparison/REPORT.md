# 054 봉인 보정 비교

사용자의 12개 봉인은 단일 검수자/전체20초 범위/원래packet/append-only12기록/봉인SHA와 일치했다.
원본은 known7/목록밖선언2/말소리3다. 모델점수 계산 전 기존 제공자 metadata에서
`踊り子 / vaundy`의 제목·가수·trackId가 `it1714599984`와 정확히 일치했다.
원본을 고치지 않고 strict7과 metadata연결8을 별도 동결했다. 이 연결은 추론 전에 잠갔고 fuzzy/버전추측을 하지 않았다.

| 기준 | known | raw top1 / top5 | cosine top1 / top5 | 기존cosine 올바른채움 |
|---|---:|---:|---:|---:|
| 원본 엄격 해석 | 7 | 5/7 / 6/7 | 5/7 / 6/7 | 4/7 |
| 제공자 완전일치 연결 포함 | 8 | 6/8 / 7/8 | 6/8 / 7/8 | 4/8 |

두 경우 수락한 정답은 같은4건이다. 연결 후 알려진곡 분모가7→8로 늘었으며 수락한 정답 수는 늘지 않았다.
원래 사람의 목록밖 선언2개는 Dataset/원본 봉인에 그대로 남아있다. 다른 하나인 George Benson 선언은
엄격/제공자 metadata에서 찾지 못한 목록밖 선언으로 유지한다. 작품·버전의 완전한 부재를 증명한 것은 아니다.

| 정책(메타데이터 연결 기준, 모두보정) | threshold | 수락 / 정답 | 알려진곡 올바른채움 | 오답수락 |
|---|---:|---:|---:|---:|
| 기존 raw 보수규칙 알고리즘 | reject-all | 0 / 0 | 0/8 | 0 |
| 기존 cosine | >=0.6362808346748352 | 4 / 4 | 4/8 | 0 |
| raw 경험적 보정후보 | <=1.0432654102842878 | 4 / 4 | 4/8 | 0 |
| cosine 경험적 보정후보 | >=0.7248935699462891 | 4 / 4 | 4/8 | 0 |

raw 보수규칙은 known_rank_error로 전부 거절한다. 새후보는 모든 확정score경계와reject-all을 비교해
보정 관측정밀도>=95% 중 정답채움을 최대화한 결과다. 단일threshold로 기존cosine보다 더 채우지 못했다.
원래threshold·서비스정책·모델·참조는 바꾸지 않았다. 결과의4/4는 같은자료로고른 보정값이다.
051게이트는 role/자료재사용/보정source중복/반복source/정책사전잠금없음/비확률표본/독립성미확인/통계미달로 차단했다.
조건부 정확이항 p값은0.81450625이며독립 정밀도95% 달성 근거가 아니다. 서비스승인은false다.

| 청취 항목 | declared / metadata ID | raw rank | cosine rank | 상태 |
|---|---|---:|---:|---|
| 0 | Candy / s018 | 1 | 1 | 기존cosine수락 |
| 1 | Magnetic / it1734500896 | 3 | 4 | 두방식top1다름 |
| 3 | 목록밖踊り子 / metadata it1714599984 | 1 | 1 | 정확한1위지만낮은점수·거절 |
| 4 | NO눈치 / it1527236998 | 1 | 1 | 정확한1위지만낮은점수·거절 |
| 5 | Hmm-cheat / it1715640928 | 15 | 10 | 두방식top5밖 |
| 7 | NO눈치 / it1527236998 | 1 | 1 | 기존cosine수락 |
| 8 | Candy / s018 | 1 | 1 | 기존cosine수락 |
| 9 | RUDE! / it1875146815 | 1 | 1 | 기존cosine수락 |

나머지말소리3/목록밖선언1은전부보존했다. 원래12개 중 어려운경우를삭제하거나라벨을점수에맞춰바꾸지 않았다.
전체405순위/원래선언/strict와metadata해석/전체frontier/영상별 고정후보 지표는 calibration-results.json에 있다.
같은NO눈치의 두20초는cosine0.46378362와0.90254235로 다르다. 낮은점수의원인이 참조구간/가창상태/모델인지 확정하지 않았다.

GTX1080에서12개새query를float32(1,1024)로추출했다. 12개의decoded SHA는서로다르고길이는모두19.993015873초다.
실패0, Opus경고12개는보존하고길이·shape·유한norm/해시검사를통과했다. 임시오디오는삭제했다.
모델load4회합계71.813초, 다운로드287.148초, decode2.961초, feature+embedding66.099초다.
이수치들은 측정구간별합계이며 코드검증·프로세스시작/전체SEG를포함한 서비스처리시간이아니다.
재실행은24part파일불변/추가model-load0/점수재실행false였다. 405곡810참조·checkpoint bytes는동일하다.

[MLflow 결과](http://127.0.0.1:5050/#/experiments/1/runs/f4e30439ef95437685861c2b2619ddd4)
Dataset `d-377d0ddd36eb4d84833ecbc040886fe0`: 봉인원본+두정체해석12행.
recorded_output Trace12+readiness1, Issue `iss-99ab23c2a272486282997bdf13c2ebba`.
Trace게시시간은 실제추론시간이아니다. 원래052준비Dataset의12개빈expectations와 부모5run/4Dataset/2Issue는유지했다.
publisher lint의긴문자열2개는 게시전에고쳤으며실패한publication run을만들지않았다.

E: `E:/TrackSync/experiments/review-054`, 결과SHA `71bab7783dc42a1e54b0b8d535e4ccd3260fddda1ae6cf4bb4cb897f1c572960`.
원봉인SHA `97e12c6eaf29f4d4cdfd790d7a5a71a852b6947a50bae1921e4ab858df5e2d26`.
F: `F:/TrackSync/experiment-backups/20261124-140000-054` 230파일SHA/SQLite integrity ok/DB전체28run.
과거artifact는049→050→052→054증분, 모델원본은047백업이다. source-review-052에새사람봉인도보존했다.
기존보호199/source원본63불변. 최종source/Gitbundle/원문검증로그는E/F final-evidence에추가검증한다.

태스크검증931 passed,3171Stmts/0Miss/628Branch/0BrPart/100%. 최종고정7단계/전체커버리지표는 spec.md와 .agent-reports/054.md에기록한다.
다음은 NEXT_VALIDATION.md다. 현재사용자추가청취/재봉인은요청하지않는다.
