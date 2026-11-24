# 062 검수 봉인 보충 계약

기존 blind_044_server의 봉인 manifest는 recognition_scored=false로 고정돼 있다.
062는 추론 뒤 수락 표본을 뽑으므로 이 값을 그대로 재사용하면 실제 실행과 다르다.
과거 서버/검수/manifest와 최초062선정계약은 수정하지 않는다.

이번 batch용 review_062_server.py는 기존 서버의 버전 분리 snapshot으로 동일 입력/검증/화면/로컬보안 흐름을 유지한다.
새 봉인 manifest는 recognition_scored=true, predictions_exposed_to_reviewer=false를 기록한다.
packet 폴더 protocol.json에는 정책/프레임/표본SHA·실제 추론 완료·예측 비노출을 기록하며 packet-manifest로 잠근다.
화면과 API에는 모델 예측/점수는 제공하지 않는다. UI는 기존 blind_044.html을 그대로 재사용한다.
이 파일과 이번 server source SHA를 sample receipt에 포함한다. 새 inference/모델조건/표본설계 변경은 없다.
합성 fixture만으로 완전 저장/봉인/재로드/manifest를 확인하며 실제 사람 정답을 생성하지 않는다.
