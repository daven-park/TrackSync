# 044 계약

## 동결 packet / CLI

`scripts/blind_044.py --stage packet --calibration <public metadata JSON> --test <public metadata JSON> --output E:/TrackSync/experiments/review-044`.
JSON은 yt-dlp 공개 id/title/duration/chapters/channel_id/upload_date/webpage_url만 담는다.
실제 기본 선정: 2E5P68G2Qd4(calibration), Vo_S64wox3U(test). 공개 채널 UCNeOSEW0pgQE0Pr6IbjI63A의
최근35개에서 기존 개발 ID를 빼고 제목에 명시적 '노래방'이 있는 첫2개를 골랐다. 추론/음원 취득 없음.
원본 metadata/검색 목록/도구 버전/선정 근거는 private evidence에 보존한다.

036 `ReviewPacket/PacketPayload/ReviewChapter`를 재사용한다. 별도44 schema의 packet-manifest가 source/protocol/code/405곡 reference SHA를 묶는다.
catalog는042의405개 metadata를036 CatalogEntry로 투영하고 reference ID집합과 일치시킨다. 동결 후 정답을 보고 곡을 추가하지 않는다.
각 방송: 길이>=60초이며 제목에 '노래 |' 또는🎤가 있는 챕터를SHA256(`44:video_id:chapter_index`) 순으로4개 고른다.
해당 챕터 안 hash 기반 위치의20초를 사용하고, 전역표본은 기존 audit_windows(seed44,count2,length20)에서 중복일 때 seed를 증가시킨다.
clip은 겹치지 않으며 영상 범위 안에 있다. 화면 chapter.title은 '짧은 청취 n'뿐이며 원본 챕터 제목/정답/점수는 없다.
노래 챕터 표본은 metadata-enriched sampling일 뿐 gold singing이 아니다. 두 stratum의 지표를 합쳐 방송 전체 정확도로 쓰지 않는다.

## 로컬 server (앱 API/DB 변경 없음)

`scripts/blind_044_server.py --root ... --port 8766`는127.0.0.1만 bind한다. localhost UI를 사용한다.
허용 경로만 응답하며 metadata/서버 파일 경로 노출·임의 정적 파일 제공 없음. GET127루트는localhost로307.
Host는 localhost/127.0.0.1만, POST Origin은 동일 로컬 포트만 허용한다. JSON 본문은64KiB 이하, extra forbid.

- GET `/health`: status ok, synthetic, packet hash.
- GET `/api/packet`: 모델 결과 없는036 packet payload+hash.
- GET `/api/state`: 전체/저장 수·최신 item별 사람 판정·ready_to_seal. 없는 판정은 미검수다.
- POST `/api/review`: packet_sha256,video_id,chapter_index,reviewer,kind(singing/talk/bgm/uncertain),
  target(catalog_song/out_of_catalog/not_applicable/unresolved),song_id nullable,title/artist,
  listened_independently=true,predictions_seen=false (두 선언은 요청에 필수).
  시간은 해당20초로 서버가 생성하고 ReviewDocument/validate_review로 검증한다.
  entire20s 혼합/불명확은 uncertain/unresolved/null, singing 미상은 singing/unresolved/null이다.
  singing/out_of_catalog는 제목/가수 필수, talk/bgm은 not_applicable/null만 허용한다.
  저장은 reviews.jsonl append/fsync, 동일 item의 동일 내용은 duplicate=true, 수정 판정은 새 줄. 시각은 서버 UTC.
  200 {saved:true,duplicate,reviewed,total}; validation422 {detail}; origin/host403; unknown404.
- GET `/api/export`: 최신 판정을 모은036 ReviewDocument, 미검수 chapter는reviewed=false/spans=[]라 봉인 불가.
- POST `/api/seal`: 명시적{name:reviewer}가 아니라 빈 JSON {}. 최신 저장된 review 전체를validate_review하고
  sealed/<canonical_sha>/review.json·packet.json·manifest.json을불변 보존. 사람 이름이여럿이면 봉인 거절.
  200 {sealed:true,review_sha256,synthetic}; 미완료/변경422. 봉인은 사람의 선언·형식 검증이지 청취 증명이 아니다.
  아직 없는 라벨 Dataset/HUMAN feedback을 만들지 않는다.

## 화면

`scripts/blind_044.html`: 038과 같은 공식 YouTube Iframe API 외 별도 UI 프레임워크 없이 localhost iframe을 제공한다.
자동재생 없이 준비하고 사용자가 클릭하면 소수초 start/end로20초를 재생한다. API/영상 연결 실패는 재연결·원본 링크를 표시한다.
최초 '이 화면의 구간을 직접 듣고 모델 결과 없이 판단합니다' 체크와 검수자(기본 local_operator)를 요구한다.
한 항목씩 노래/말소리/배경음악/섞임·모름, 노래일 때만405곡 수동 검색/목록 밖 제목·가수/곡명 모름을 선택한다.
선택되지 않은 기본값은 gold로 저장하지 않는다. 저장 성공 후 다음 미검수, 마지막엔 봉인 버튼과 완료 안내.
미완료도 이전/다음 이동, 입력 오류/네트워크 실패시 같은 항목 유지. JSON 수동 편집 요구 없음.
빈 packet/에러는 한국어로 표시. 라이트/다크 토큰·375px·키보드 label/focus/aria-live.

## 평가 잠금

`scripts/status_044.py --root ...`는 검수 내용 없이 split별 저장 수·봉인 여부만 출력하는 후속 진입점이다.
봉인된 경우에만 기존 review를 검증해 `sealed/<review_sha>/splits/{calibration,test}-review.json`과 SHA manifest로 분리한다.
test 내용을 터미널에 표시하지 않는다. 후속 에이전트는 전체 `/api/state`·`/api/export`·reviews.jsonl을 출력하지 않고
이 명령으로 준비 상태를 확인한 뒤 calibration 파일만 사용한다. test 파일은 별도 configuration lock 후에만 연다.

새 두 방송은 아직 점수 미열람인 독립 수집 후보이며 실제 선언 완료 전 gold가 아니다.
calibration과 test의 라벨 파일/통계를 구분하고, 후속 평가는 calibration으로만 조건을 결정해lock을기록한뒤 test1회.
raw CLEWS `sum((q-r)^2)/dimension`를 primary로 새로 추출하고 raw/norm·코드/checkpoint·audioSHA를 보존한다.
기존 cosine은 secondary. raw에 기존 cosine threshold를 재사용하지 않는다. test를 보고 튜닝하면 새 test가 필요하다.
이12개만으로 전체 SEG/서비스 승인을 주장하지 않는다. 해당 조건을 protocol 및 MLflow planning run에 기록한다.
