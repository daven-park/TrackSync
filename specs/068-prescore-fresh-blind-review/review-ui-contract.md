# 068 검수 연결 세부 계약

원래 계약의 '기존 Music검색'은 기존 blind044 화면의 로컬 catalog 검색과 구분해야 한다.
실제 코드는 로컬 목록/같은 providerID locale alias 검색이며 온라인 Music 검색 API는 없다.

- 이번 별도 `blind_068.html`은 기존 blind044 HTML을 보존한 버전이며 iframe/판정/목록검색/직접입력/봉인 동작을 재사용한다.
- 직접입력 제목·가수를 변경하면 'YouTube Music에서 검색 · 새 창' 링크에 URL encoded query를 연결한다.
  도메인은 https://music.youtube.com/search 이며 링크가 검색 결과/공식 여부를 자동 판정하거나 정답을 생성하지 않는다.
- `review_068_server`는 이 HTML을 제공하고 recognition_scored=false로 봉인한다. 기존 서버·HTML·봉인에는 영향 없다.
- 화면 상태: 로딩/연결실패 재시도/8개 미검수/저장/전체검수 후 봉인. 예측·점수는 노출하지 않는다.
- localhost8774, iframe20초, 목록의 title/artist 검색·추가3곡 locale alias, Music 외부 검색 링크,
  격리 저장/재시작/봉인과 불완전 봉인422/외부Origin403을 확인한다. 실제 root는0검수로 유지한다.
- 라이트·다크·375px 및 콘솔을 직접 확인한다. 실제로 오디오를 청취해 정답/가창자를 확인했다는 주장은 하지 않는다.
