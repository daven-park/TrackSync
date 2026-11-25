# 067 내부 실험 계약

제품 API/UI/DB 계약 변경 없음. FR-15의 참조 실험과 NFR-01/10의 원본 정리/추적성 범위다.

- `scripts/prepare_067.py`: `discover(root)` → 공식 Music metadata와 기존 Apple locale 증거의 별도 receipt.
  `prepare(root)` → 새 source-plan/input manifest. `verify(root)` → 고정 입력 SHA 검증.
- `scripts/reuse_067.py`: `reuse(root)` → GPU 환경의 prepare_066.bind_execution을 먼저 실행한 뒤 기존 NPZ를 byte동일 복사한다.
  원래 metadata/실행 lock/source-plan/NPZ SHA를 보존하고 새 논리 메타데이터와 reuse-receipt를 분리한다.
- 새 source는 b7ewo5CIkM8만 허용한다. same Apple ID1534620183·single album·duration 오차 max(3초,2%)·
  same-ID title aliases·artist·Music ATV/Provided/Auto-generated·public/nonlive/channel을 기존 qualifier로 검증한다.
  source 선택은 066 접근 실패와 공식 metadata에 근거하며 query 점수를 사용하지 않는다.
- 기존 성공 1191276302/1277571225 source 행은 원본과 정확히 같아야 한다. part NPZ는 byte동일이고 원래 verify_part가 통과해야 한다.
  새 source-plan/실행 lock을 가리키는 자식 metadata는 원본 metadata를 대체하지 않는다. 재사용 latency는 원래 추출 때의 값이다.
- `embed_066.run(newroot,1,480)`를 변경 없이 재사용한다. 새 GPU inference는 최대2, query0/학습0이다.
  실패 시 원래 실패와 새 실패를 각각 보존한다. 인증 우회·커버·다른 곡·점수 기반 구간 선택 없음.
- `scripts/compare_067.py`: 계보 검증 후 compare_066.compare(root). full success는 원래810행/float64 norm 동일,
  408곡816행과 같은8query/θ로 비교한다. generic `new_reference_vectors=6`은 baseline대비 추가량이다.
  별도 recovery accounting은 `reused_reference_vectors=4`, `new_model_inferences=2`를 기록한다.
  원문 라벨/strict identity는 그대로 두고 expanded membership만 별도 필드다. 개발·consumed gate이며 서비스 승인 false.
- 게시 코드는 새 run/Trace/Issue, Dataset0, 부모 불변 및 재게시0을 검증한다. E/F/SQLite readonly backup/git bundle을 SHA 검증한다.
- 재사용/변조·metadata identity 거절·부분실패 차단은 격리 I/O 확인이다. pytest source100%와 실험 scripts 검증을 구분한다.
