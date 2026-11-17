# 036 계약

## 순수 검수 검증

`src/setlister/pipeline/label_review.py`, MLflow/웹/torch 의존 없음. DTO는 frozen/extra forbid.

- `ReviewKind`: singing/talk/bgm/uncertain.
- `ReviewTarget`: catalog_song/out_of_catalog/not_applicable/unresolved.
- `ReviewChapter`: video_id, chapter_index, start/end(유한 비음수), title.
- `ReviewSpan`: start/end, kind, target, expected_song_id(str|null 필수), title/artist(기본빈값), evidence(필수).
- `ChapterReview`: video_id, chapter_index, reviewed(bool), spans(list[ReviewSpan]).
- `ReviewDocument`: schema_version=1, packet_sha256(SHA256), reviewer(비어 있지 않음), reviewed_at(aware datetime),
  listened_independently(bool), predictions_seen(bool), chapters(list[ChapterReview]).
- `validate_review(document, packet_sha256, chapters: Sequence[ReviewChapter], catalog_ids: set[str]) -> str`:
  선언/자료 hash/완전성/시간 범위/target를 검증하고 정규 JSON SHA를 반환한다.
  챕터 식별자는 전체 집합과 정확히 같아야 하며 각 챕터의 span은 시작부터 끝까지 순서대로 연속이다(abs tolerance0.001초).
  양의 구간만 허용한다. 모든 chapter reviewed=true, 독립청취=true, predictions_seen=false다.
  singing/catalog_song은 알려진 ID를 요구한다. singing/out_of_catalog는 null ID·제목·아티스트를 요구한다.
  singing/unresolved와 uncertain/unresolved는 null ID로 남겨 별도 제외 집계한다. 토크/BGM은 not_applicable/null만 허용한다.
  이는 사람의 선언/형식 검사이며 실제 청취를 자동으로 입증하지는 않는다.

## CLI·파일

`scripts/review_036.py --stage packet --output E:/TrackSync/experiments/review-036`.
입력 기본값은 docs/experiments/candidates/manifest.json·개별 metadata JSON·data/catalog.csv다.
출력은 index.html·review-data.json(packet payload+SHA)·원본 입력 SHA 목록이다.
카탈로그는 수동 선택용 전체400곡이며 정답/예측 키는 없다. chapter title은 출처 메타데이터이며 정답으로 복사하지 않는다.
동결 역할: MNGY0OSDY0I=calibration, iStEwGIhjDo/cEcuK4Wb7FI=test. 개발 영상 A/B/D는 별도다.
토크 영상이라는 선정 가정도 라벨로 자동 변환하지 않는다.

`--stage seal --review <JSON> --output <packet-directory>`는 저장된 packet SHA와 라벨 형식을 검증하고
content-addressed sealed/<review_digest>/에 원본 검수 bytes·packet·manifest를 기록한다. 같은 내용만 재사용, 변조 사본 거절.
등록 태그 run_kind=human_declared_label_review, recognition_scored=false, listening_evidence=reviewer_attestation.
합성 실행 확인은 `--synthetic`로 표시하고 실험명을 TrackSync/tooling-validation으로 분리한다.
실제 검수가 없으면 라벨 등록 run을 만들지 않는다. packet 생성은 추론을 수행하지 않는다.

## 검수 화면

외부 의존성 없는 scripts/review_036.html 템플릿. 로컬127.0.0.1:8765에서 전용 packet 디렉터리만 제공한다.
5060/5061은 Chromium 제한 포트여서 사용하지 않는다. 합성 UI 확인 서버는8766으로 분리한다.
음원 사본은 만들지 않고 원본 YouTube 시각 링크로 직접 재생한다. 자동 재생 없음.
62개 챕터 목록·검수완료 수·검수자·독립청취/예측미열람 선언·구간표·수동 곡검색·초안 JSON 입출력을 제공한다.
미검수는 기본 상태이며 초안 저장을 완료/봉인으로 표현하지 않는다. 구간은 여러 개로 나눌 수 있다.
singing을 택해도 catalog ID/NONE을 자동 선택하지 않는다. 오류/불러오기 실패/빈 상태를 한국어로 표시한다.
실제 자료에서는 모델·유사도·SEG 예측을 보여주지 않는다. 합성 fixture 테스트 결과는 실제 정답으로 저장하지 않는다.
검수 화면의 로컬 draft는 packet SHA별 browser storage로 격리하고 JSON 수동 저장도 제공한다.

## 후속 단계

원본 metadata/동결 catalog/검수 source bytes/declared-review manifest를 연결한 뒤 후속 평가 스펙을 정의한다.
primary geometry는 CLEWS 공식 raw 제곱유클리드/차원수,033 L2 cosine은 사전 선언한 진단 비교다.
설정 선택은 기존 development, threshold는 calibration, 최종 test는 설정 동결 후1회다.
실제 PANNs 후보의 검출·분할·오수락과 SONG/NONE·uncertain 제외량을 함께 보고한다.
서비스 승인 목표는 PRD상 아직 미확정이다. baseline 결과와 근거를 사용자에게 제시하고020 제품 결정을 한다.
