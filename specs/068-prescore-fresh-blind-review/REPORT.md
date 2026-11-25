# 068 실제 준비 결과

원래 리코·리제 조건은 리제 native chapter0으로 미완료였고, 리코 첫 후보에는 팰월드 서버가 언급되어 채택하지 않았다.
그 조건의 producer/metadata/initial-lock를 그대로 보존하고 별도 recovered 조건을 문서화한 뒤 실행했다.
초기 control traceback 출력1개는 GREEN 로그 이름을 다시 쓰며 미보존됐다. 원래 producer/입력/응답/보류 결과는 불변이며
동일 실패를 `068-original-condition-replay.log`로 재현했다. 재현 출력은 최초 실행 로그와 구분한다.

| 새 source | 영상 | 적격 named chapter | 표본 |
|---|---|---:|---:|
| 유즈하 리코 | tDupSE4Z0j8 · 8월을 여는 새벽 노래방! | 19 | 4 |
| 시부키 | VRyb_ElySLA · 9개월만에 돌아온 정규 노래방! | 33 | 4 |

기존16영상/7가창자 제외, source channel2개 서로 다름. source별 고정 seed로4개씩 뽑은 midpoint20초 총8개/160초다.
source별 추출 확률은4/19·4/33으로 서로 다르다. 전체52chapter의 단순 무작위8개라고 주장하지 않는다.
곡명/catalog 일치나 모델 점수로 선택하지 않았다. 가창자·실제 가창·chapter 힌트의 정답 여부는 청취 전 미확인이다.

067 참조408곡816행 SHA aad2786a430bad211f26ff9be0f72b5f1d4795f081c81a689c23507668521c67,
모델/임계값0.5815728306770325 고정. 새 query/ref/model inference0, 학습0, 사람 정답0.
packet SHA d98be1658a50e0059eb97a9a9c3a7e00359f4c6b007ad6aa10afbb08b2b0d54f.
원본 gold/기존 평가/실패066·068 조건을 수정하지 않았다.

검수 URL: http://localhost:8774/ . iframe 지정20초 cue, 로컬 목록/제공자 locale alias 검색·직접입력·봉인.
직접입력 제목/가수의 YouTube Music 검색 링크는 새 창을 여는 기능이다. 검색 결과를 자동 정답으로 만들지 않는다.
실제 root는0/8 상태로 유지했다. 격리 copy에서만 합성 HTTP 저장/재시작/봉인·Origin403/오입력422를 확인했다.
봉인 manifest recognition_scored=false / predictions_exposed=false 확인. 라이트·다크·375px 가로넘침0/앱콘솔0.
스크린샷과 링크 query 인코딩 증거는 `.agent-reports/068-{light,dark,mobile}.png` 및 UI verification JSON이다.
영상을 실제로 청취해 정답을 확인한 것은 아니다.

MLflow run33644e63519f48ed899cd3b6b6509ffd / Dataset d-b99bc19f791f4c569c994d7afd148bfe.
pending8행·expectation0, Trace8+요약/Issue. 부모19run/9Dataset/15Issue·2882원본/199보호SHA 불변·재게시 추가0.
이것은 새 소규모 pilot 검수 준비이며 운영 정밀도95% 인증이나 전체 segmentation 평가가 아니다.

고정 회귀 검증 원문/전체 coverage 표/AC/commit/backup/bundle은 `.agent-reports/068.md`와 final-close receipt에 기록한다.
