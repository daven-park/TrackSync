# 068 계약

제품 API/UI/DB 변경 없음. 기존 standalone 검수 UI를 새 packet에 연결하며 미래 gold를 추측하지 않는다.

- `prepare_068.init(root)`: 067 references/model/condition 및 기존 영상·가창자 제외 목록을 metadata 탐색 전에 잠근다.
  새 source는 리코 archive UCVZcw2SMyL6h5CfKSCs42_A, 리제 archive UC5qsIJIixQI5k2FfkW1j1NQ의 노래방 영상 각1개다.
  고정 검색어는 각 `<리코|리제> 다시보기 노래방`, `<유즈하 리코|아카네 리제> 노래방 풀버전` 순서, 결과8개씩이다.
- `discover_068.discover(index)`: 순서대로 첫 적격 영상을 선택한다. public/nonlive·1200초 이상·정확 archive channel·
  title에 노래방/노래뱅·모음/모아보기/합동/킬링보이스/같이보기/같이 보기/월드컵/게임/마크/뮤직어워즈/시상식 제외.
  실제 chapter의 이름과 길이60~900초, 토크/잡담/인사/대기/엔딩/오프닝/쉬는/공지/리액션/게임/같이 제외, 최소4개.
  source별350초 이내 재개 가능한 metadata-only 명령이며 접근 실패/제외 근거를 보존한다. 제목·메타데이터는 gold가 아니다.
- `prepare_068.prepare(root)`: sorted chapter 중 seed `68:chapter:<video_id>`의 uniform sample4개씩;
  각 chapter midpoint20초, 표시 순서 seed `68:display`. 총8. catalog/점수 선택0.
  frame/조건/code/source SHA를 잠근다. 원본067 index/810행/실패066 변경 없음.
- `packet_068.prepare(root)`: packet_for를 재사용,408catalog/test split/8chapter의 generic 표시만 노출한다.
  제목 정답·예측·점수는 API packet에 넣지 않는다. 기존 제공자 alias와 추가3곡 locale alias는 sameID로 연결한다.
- `review_068_server`는 기존 review_062_server의 별도 버전이며 recognition_scored=false, port8774,
  defaultroot=review068이다. `/api/state`,`/api/catalog`,iframe/Music검색·저장/봉인/백업은 기존 형식이다.
  실제 root에 합성 검수/봉인 금지. 격리 copy에서만 저장/재시작/seal/오류·Origin을 검증한다.
- `log_068.publish`: test-pending Dataset8행/expectation0·기록용 Trace8+요약/Issue. 추론0·성능 null·서비스승인false.
  부모19run/9Dataset/15Issue와 기존 Dataset행/원본SHA 불변, 재게시0. E/F +readonlySQLite백업 +git bundle.
- 표본 모집단은 metadata로 정한2방송의 적격 chapter 집합이다. 실제 가창자 독립성은 미확인이고8개로 운영 정밀도95%를 인증하지 않는다.
  검수 완료 후 별도 스펙에서 고정 조건으로 query 추론·평가하며 결과에 맞춰 이번 packet/조건을 수정하지 않는다.
