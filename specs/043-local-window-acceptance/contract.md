# 043 계약

`src/setlister/pipeline/window_acceptance.py` (순수, numpy/torch/웹 의존 없음):

- `WindowVote`: frozen/extra forbid. start>=0, end>start, song_id/secondary_id(str|null), score/second_score 유한·순서.
- `WindowPolicy`: threshold 유한(default 0.6362808346748352), margin>=0(default .05), hop>0(default10), min_windows>=2(default2).
- `WindowDecision`: accepted bool, reasons list[str].
- `decide_window(vote, policy)->WindowDecision`: below_threshold, small_margin(1e-12 경계 허용), secondary_unavailable/model_disagreement를 모두 기록.
  accepted는 이유가 없을 때뿐이다. 모델 합의는 같은 시간 창이며 CQTNet에 CLEWS threshold를 적용하지 않는다.
- `SupportedSpan`: start/end/song_id/window_count/min_score. 가창 경계가 아닌 검색 지지 창의 합집합 외곽.
- `supported_spans(votes:Sequence[WindowVote],policy)->list[SupportedSpan]`: 엄격한 start 오름차순 요구.
  수락 창이 바로 연속하고 같은 song이며 start차<=hop+1e-6, 시간상 공백이 없을 때만 연결한다.
  보류 창은 연결을 끊는다. min_windows 미만은 버린다. 입력은 수정하지 않는다.

`scripts/replay_043.py --root E:/TrackSync/experiments/review-043 --source .../review-042`:

- 최초 실행에서 protocol.json과 042 manifest/protocol/expanded refs/현재 코드 SHA를 입력 manifest로 고정한 뒤 결과 계산.
  재실행 시 조건/입력/코드 불일치를 거절한다. 원본 JSONL은 042 prefix 보존 규칙을 따른다.
- 전체 83개, 400/405 각각, 각 창에서 곡별 reference max 코사인을 계산한다. local point gate와 2연속 지지 구간을 별도 저장한다.
- 6개 confirm/correct의 원래 20초 preview만 identity label로 사용한다. 이 밖의 창/지지 구간은 unreviewed, 전체 자동 정확도 없음.
  unsure 2개는 NONE으로 바꾸지 않는다. 원래 042 전체 후보 수락과 창별 수락 분모를 섞지 않는다.
- 각 확정 곡 preview에서 동일 song ID의 모든 reference 창을 제외하고 재검색한다.
  metadata의 동일 provider ID 또는 정규형 제목+가수에 해당하는 ID도 함께 제외한다. 이 제외 집합/증거를 저장한다.
  버전/별칭의 완전성을 보증하지 않으며 이 실험은 counterfactual_unknown_proxy, 실제 out-of-catalog/talk/BGM 정답이 아니다.
- 결과에 2개 불일치 후보의 전체 창별 순위·점수·동일창합의·preview 위치를 포함한다. 원인 확정에는 실제 청취가 필요하다.
- raw vector norms가 유실된 캐시라 official_raw_distance=blocked_normalized_cache로 기록한다.
  공식 구현: https://github.com/sony/clews/blob/main/models/clews.py (distances, nsqeuc).

`scripts/log_043.py --root ...`: 신규 run, parent=042, dataset_role=assisted_development_diagnostic,
eligible_for_independent_test=false. 관측은 recorded_output, 추론 trace 시간으로 해석하지 않는다.
사람의 새 정답/피드백 생성 없음. 내용 fingerprint 같은 재게시만 재사용하며 변경은 거절한다.
보고서는 6개 선택 편향·정답 이후 reference 확장·proxy 한계·실제 BGM/talk 검증 불가와 독립 평가 준비를 명시한다.
