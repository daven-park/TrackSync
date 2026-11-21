# 038 계약

scripts/assist_037.html에 player host를 항목 렌더 시 만든다. YouTube 공식 IFrame API를 한 번 로드하고
YT.Player가 iframe을 생성한다. playerVars는 실제 location.origin과 location.href를 origin/widget_referrer로,
start=floor(preview_start), end=ceil(preview_end), controls=1, playsinline=1, autoplay=0을 사용한다.
referrer policy는 strict-origin-when-cross-origin, iframe은200px 이상 높이·전체 너비다.

‘해당 구간 재생’ 버튼은 loadVideoById({videoId,startSeconds,endSeconds})를 사용해 같은 player로 다시 듣는다.
API/플레이어 준비 전에는 재생 버튼을 비활성화한다. 준비됨은 PLAYING과 구별한다.
API 요청이 실패/15초 내 준비되지 않으면 안내와 ‘플레이어 다시 연결’ 및 원본 seek 링크를 제공한다.
onError는100/101/150(영상 이용/임베드 제한),153(플레이어 식별 설정),기타 오류를 구분해 설명한다.
onAutoplayBlocked는 ‘영상 안의 재생 버튼을 눌러 주세요’로 안내하며 실제 소리가 났다고 주장하지 않는다.

항목 전환/목록 이동/판정 후 player.destroy(), 타이머 정리, generation 비교로 오래된 비동기 callback을 무시한다.
동일 항목에서 단순 polling/검색/테마 변경은 iframe을 교체하지 않는다.
검수 버튼/서버 API/action/036 legacy 저장 키는 그대로다. 영상 재생은 검수 완료/청취 인증이 아니다.
포트8765는 유지하며127.0.0.1 문서 GET /는307 Location http://localhost:<port>/로 연결한다.
localhost 문서와 API는 같은 서버/데이터를 사용한다. POST /api/review Origin 허용 집합은
http://127.0.0.1:<port>와 http://localhost:<port>의 정확한 두 값이며 외부/다른 포트는403이다.
Origin 없는 로컬 CLI는 기존처럼 허용한다. 응답에 Referrer-Policy: strict-origin-when-cross-origin을 보낸다.
legacy 링크는 http://127.0.0.1:<port>/legacy/로 연결하고 /legacy/ 자체는 redirect하지 않는다.
037 schema_version=37/assisted_review와 action bytes/기존036 저장 키는 유지한다.

공식 근거:
- https://developers.google.com/youtube/iframe_api_reference
- https://developers.google.com/youtube/terms/required-minimum-functionality#embedded-player-api-client-identity
