# 069 내부 평가 계약

제품 API/UI/DB 변경 없음. source=E:/TrackSync/experiments/review-068-recovered, 새 root=review-069.

- `prepare_069.verified_seal(source)`: packet_068.validate·BlindStore.export/latest·validate_review를 교차 검증한다.
  같은 reviewer의8청취/원문·sealed packet/manifest/protocol SHA·recognition_scoredfalse·predictions_exposedfalse를 요구한다.
  봉인 시점은 protocol.locked_at 이후다. 실제 오디오/가창자 정체를 에이전트가 독립 청취 확인했다고 주장하지 않는다.
- `prepare_069.prepare/verify`: source 전체 snapshot,8frame,ref408/816·모델·θ=0.5815728306770325,
  원문라벨과 기존alias-provider-plan의 exact same-ID 파생 identity를 추론 전에 잠근다. 새 provider 온라인검색/오타보정0.
  input manifest/receipt에 source의 모든 파일과 frozen producer/계약/모델 근거 SHA를 남긴다.
- `embed_069`: embed_062의 별도 버전. root검증/shape816·408만변경하고 raw adapter/점수함수/고정20초를 재사용한다.
  실행 lock은 frame-lock+코드/package SHA, checkpoint/config/official_files SHA를 확인한다.
  최대4query/480초(재개가능),실패terminal·다른영상대체0·temporary audio0. 기존8query 모두 결과를 남긴다.
- `evaluate_069.evaluate`: 결과receipt·부분8vector·원래rank/θ/결정과 같은 방법으로재현(tol1e-6+전체순위/결정동일·경계보호).
  raw span/strict identity/frozen-provider derived identity를별도필드로보존한다. source별/known/outside/non-singing/미확정/실패분모를표시한다.
  평가 가능한 known은 성공known만, 전체known 채움분모는 실패 포함이다. accepted 정밀도는실제accepted만; unresolved별도.
  표본 source별4/19·4/33,선정host2개,실제voice독립성미확인/whole segmentation미평가. 글로벌95%게이트를 통과시킬 근거로 삼지 않는다.
  반복평가/감사 수치 생성은 실행 모델 추론과 구분한다. 이후 개발에 소비되면 새 독립test라고 재사용하지 않는다.
- `log_069.publish`: 새 gold Dataset8행의 expectations는 봉인 원문만; metadata identity/예측은원문기대값을대체하지않는다.
  Trace8+요약/Issue;기존068 pending Dataset8행/expectations0과 부모20run10Dataset16Issue를 불변 확인한다.
  E/F source/artifact/readonlySQLite/git bundle SHA·재게시0.
- `BRANCH-CLOSEOUT.md`: 출처별 정확한 n/역할/분모·GTX1080 실측/학습0·100% 해석 한계/공식Music 범위와 참조 실패/입력frame한계를 기록한다.
  추천/보류는 측정 근거에 연결한다. 실험 및 추적 체계 완료와 서비스95%의 입증 상태를 구분한다.
  canonical DESIGN/recognition/README에 현재 연구 후보와 서비스 미승인 상태를 명시하되 역사적 결과 파일/봉인을 덮어쓰지 않는다.
