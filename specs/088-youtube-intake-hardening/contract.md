# 088 기능 계약

`POST /jobs/youtube`의 `url`에는 073과 동일한 단일 YouTube 영상 URL 문법을 적용한다. 빈 값과 지원 밖 주소는 조회 전에 `422 {"detail":"invalid YouTube video URL"}`을 반환한다. 조회, 저장, 다운로드 작업에는 `https://www.youtube.com/watch?v=<id>`만 사용한다.

메타데이터 프로세스는 주소를 옵션 뒤에 따로 전달하고 최대 30초 기다린다. 시간 초과는 `422 {"detail":"YouTube video lookup timed out"}`을 반환한다. 프로세스 실행 실패와 잘못된 JSON 또는 객체가 아닌 메타데이터 응답은 기존 `422 {"detail":"could not read the YouTube video"}`으로 처리한다. 오류 응답에 하위 프로세스 출력이나 운영체제 세부 정보를 포함하지 않는다. 기존 파일 업로드, 인증 및 용량 제한은 그대로 적용한다.
