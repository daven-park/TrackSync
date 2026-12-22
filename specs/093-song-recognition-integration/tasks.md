# 093 태스크

## 공통

- VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` — 백엔드 라인·브랜치 100%.
- 테스트 파일 맨 위에 `pytestmark = pytest.mark.unit`을 둔다. DB는 `make_engine("sqlite:///:memory:")`와 `Base.metadata.create_all(engine)`로 만든다(tests/test_local_recognition_pipeline.py:26-30 방식).
  청크 오디오는 `tmp_path`에 빈 파일을 `touch()`한다. 실제 `data/`, 번들, 모델, GPU, 네트워크는 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 새 의존성 금지. `pipeline.py`, `db/models.py`, `api/`, `pyproject.toml`, `scripts/`, 프론트는 고치지 않는다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2, AC-3 | T1 |

### T1 OFF 기본 정책과 SUGGEST 추천 저장 단계를 만든다

- 담당: Codex
- AC: AC-1, AC-2, AC-3
- 테스트: unit — tests/test_recognition_candidates.py
  - `test_default_policy_is_off_and_never_calls_ranker` — `RecognitionPolicy()`의 `mode is RecognitionMode.OFF`, `top_k == 3`. 기본 정책에서 순위기 호출 0, `ranker=None`이면서 SUGGEST일 때도 0. 반환값은 contract.md 2절 표의 OFF 줄과 같다. 추천 행 0, 트랙 필드 그대로.
  - `test_policy_rejects_out_of_range_k_and_unknown_fields` — `top_k=0`, `top_k=6`, `RecognitionPolicy(mode="autofill")`, 정의되지 않은 필드는 `pydantic.ValidationError`.
  - `test_suggest_saves_distinct_top_k_without_naming` — 가짜 순위기가 `[A 0.9, A 0.8, B 0.7, C 0.4, D 0.3]`(RankedSong)를 반환하고 `top_k=3`. 추천 rank 1..3이 A, B, C(`list_track_suggestions`로 확인)다. 트랙의 title/artist None, method SEGMENT, confidence는 넣어 둔 값(예: 0.42) 그대로다. `suggestions_saved == 3`, `model`은 가짜 순위기의 `model`.
  - `test_saved_suggestion_confirms_through_existing_path` — SUGGEST 저장 후 `session.commit()`. rank 2 추천 id로 `confirm_track_suggestion(session, track, user, id)`를 부르면 트랙 title/artist가 그 곡이 되고, `TrackCorrectionRecord` 1건이 생기며, method는 SEGMENT 그대로다.
  - `test_skips_are_counted_by_reason_and_sum_to_candidates` — 창 없음 후보(FAILED 청크만, 청크 끝 초과, 파일 없음, 시작이나 끝이 None인 청크), 빈 결과 후보, 예외 후보(경고 로그 1건, `caplog`)를 섞는다. 그 뒤 후보도 처리된다. `skipped`는 세 키 모두 있고 값이 맞으며 `ranked + sum(skipped.values()) == candidates`다.
  - `test_window_seconds_records_each_ranker_call` — `clock`에 차례로 `[0.0, 1.5, 2.0, 2.25, 10.0, 13.0]`을 돌려주는 함수를 넘긴다. 순위기 호출 3번(정상, 빈 결과, 예외)이면 `window_seconds == [1.5, 0.25, 3.0]`. NO_WINDOW 후보에서는 `clock`을 부르지 않는다.
- 수정 파일: src/setlister/recognition/__init__.py, src/setlister/recognition/candidates.py
- 커밋: `feat(recognition): add an off-by-default suggestion step`
- 메모:
  - 클래스, 함수 시그니처, 규칙은 contract.md 1·2절을 그대로 복사한다. AUTOFILL, 임계값, 점수 저장은 넣지 않는다.
  - 창 선택은 `src/setlister/ingest/pipeline.py:118-135`와 같게 하되 pipeline.py를 import하거나 고치지 않는다. 상수는 candidates.py에 `RECOGNITION_WINDOW_SECONDS = 20.0`으로 새로 둔다.
  - 저장은 `setlister.tracklist.service.save_track_suggestions`, 확정 테스트는 `confirm_track_suggestion`, 조회는 `list_track_suggestions`를 쓴다. 이 셋은 바꾸지 않는다.
  - 테스트용 레코드는 `UserRecord(google_sub="local", email="local@example.test")`, `SourceRecord(user_id=..., status=SourceStatus.SEGMENTING)`, `TrackRecord(source_id=..., start_time=..., method=TrackMethod.SEGMENT)`, `ChunkRecord(..., status=ChunkStatus.DONE, audio_path=str(path), start_time=..., end_time=...)`(tests/test_local_recognition_pipeline.py 참고).
  - 가짜 순위기는 테스트 파일 안의 작은 클래스(`model` 프로퍼티와 `rank` 메서드)로 만든다. `Mock`을 쓸 때도 반환 타입은 `list[RankedSong]`이다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT
