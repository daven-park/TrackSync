# 00 — 선행 기반 (완료)

tasks.md가 생기기 전에 만든 기반. 테스트 함수 1개 = 1행으로 회고 기록한다. 커밋은 그룹 단위 일괄
(`1a8e373`, `98a428b`, `f44b942`, `6c9a5e6`, `abb589c`).

## F-1 Phase 0 레퍼런스 매칭 골격

합성 임베딩으로 인덱싱/최근접 검색 배관을 먼저 검증하고, 실오디오 chroma 베이스라인을 붙였다.
M4 곡 인식(REC)에서 재사용한다.

| ID | 동작 | 테스트 |
|---|---|---|
| F-1.1 | 시드 카탈로그 CSV 행을 곡 모델로 파싱한다 | test_seed_catalog.py::test_load_seed_catalog_parses_csv_rows |
| F-1.2 | 열이 빠진 카탈로그 행을 거부한다 | test_seed_catalog.py::test_load_seed_catalog_rejects_row_missing_a_column |
| F-1.3 | 예상 밖 열이 있는 카탈로그 행을 거부한다 | test_seed_catalog.py::test_load_seed_catalog_rejects_row_with_unexpected_extra_column |
| F-1.4 | Da-TACOS 1차원 특징 벡터를 읽어 정규화한다 | test_datacos_loader.py::test_extract_loads_and_normalizes_1d_feature_vector |
| F-1.5 | Da-TACOS 2차원 특징 행렬을 평균 풀링한다 | test_datacos_loader.py::test_extract_mean_pools_2d_feature_matrix |
| F-1.6 | source_path 없는 연주는 Da-TACOS 추출에서 거부한다 | test_datacos_loader.py::test_extract_without_source_path_raises_value_error |
| F-1.7 | 0 벡터를 0으로 나누지 않고 처리한다 | test_datacos_loader.py::test_extract_handles_zero_vector_without_dividing_by_zero |
| F-1.8 | 예상 밖 배열 모양을 거부한다 | test_datacos_loader.py::test_extract_rejects_unexpected_array_shape |
| F-1.9 | 같은 오디오는 chroma 유사도가 1에 가깝다 | test_chroma.py::test_identical_audio_scores_near_one |
| F-1.10 | 옥타브만 다른 같은 음은 유사도가 높다 | test_chroma.py::test_same_pitch_class_different_octave_scores_high |
| F-1.11 | 다른 음은 같은 음보다 유사도가 낮다 | test_chroma.py::test_different_pitch_classes_score_lower_than_identical |
| F-1.12 | 무음은 0 벡터를 0으로 나누지 않고 반환한다 | test_chroma.py::test_silent_audio_yields_zero_vector_without_dividing_by_zero |
| F-1.13 | source_path 없는 연주는 chroma 추출에서 거부한다 | test_chroma.py::test_extract_without_source_path_raises_value_error |
| F-1.14 | chroma CLI가 유사도를 출력한다 | test_chroma.py::test_main_prints_similarity |
| F-1.15 | 빈 벡터 저장소 검색은 빈 목록이다 | test_vector_store.py::test_search_on_empty_store_returns_empty_list |
| F-1.16 | 차원이 다른 벡터 추가를 거부한다 | test_vector_store.py::test_add_with_wrong_dimension_raises_value_error |
| F-1.17 | 0 벡터 추가 시 0으로 나누지 않는다 | test_vector_store.py::test_add_zero_vector_does_not_divide_by_zero |
| F-1.18 | 0 벡터 질의 시 0으로 나누지 않는다 | test_vector_store.py::test_search_with_zero_query_does_not_divide_by_zero |
| F-1.19 | 가장 가까운 벡터부터 반환한다 | test_vector_store.py::test_add_and_search_returns_nearest_first |
| F-1.20 | 지정한 id를 검색 결과에서 뺀다 | test_vector_store.py::test_search_excludes_ids |
| F-1.21 | 저장 후 불러오면 같은 인덱스가 된다 | test_vector_store.py::test_save_and_load_round_trip |
| F-1.22 | 문자열 배열이 아닌 id 파일을 거부한다 | test_vector_store.py::test_load_rejects_ids_file_that_is_not_a_string_array |
| F-1.23 | id와 벡터 개수가 다르면 거부한다 | test_vector_store.py::test_load_rejects_mismatched_ids_and_vectors |
| F-1.24 | 연주 JSON 레코드를 파싱한다 | test_build_reference_db.py::test_load_performances_parses_json_records |
| F-1.25 | 필수 필드가 빠진 연주 레코드를 거부한다 | test_build_reference_db.py::test_load_performances_rejects_record_missing_required_field |
| F-1.26 | 연주마다 특징을 추출해 인덱스에 넣는다 | test_build_reference_db.py::test_build_index_extracts_and_adds_each_performance |
| F-1.27 | 레퍼런스 DB CLI가 인덱스를 만들어 저장한다 | test_build_reference_db.py::test_main_builds_and_saves_index |
| F-1.28 | 합성 커버 검색이 높은 정확도로 곡을 찾는다 | test_pipeline_synthetic.py::test_synthetic_retrieval_recovers_song_id_with_high_accuracy |
| F-1.29 | 노이즈가 커지면 정확도가 떨어진다 | test_pipeline_synthetic.py::test_higher_noise_degrades_accuracy |
| F-1.30 | 평가 CLI가 정확도 리포트를 출력한다 | test_pipeline_synthetic.py::test_main_prints_accuracy_report |

## F-2 카탈로그 API

| ID | 동작 | 테스트 |
|---|---|---|
| F-2.1 | SQLite가 아닌 URL은 SQLite 전용 옵션 없이 엔진을 만든다 | test_database.py::test_make_engine_with_non_sqlite_url_skips_sqlite_only_options |
| F-2.2 | `get_db`가 세션을 주고 끝나면 닫는다 | test_database.py::test_get_db_yields_a_session_and_closes_it_afterwards |
| F-2.3 | `/health`가 ok를 반환한다 | test_health.py::test_health_returns_ok |
| F-2.4 | 실제 HTTP로 띄운 서버가 `/health`에 응답한다 (e2e) | test_e2e_server.py::test_health_endpoint_responds_over_real_http |
| F-2.5 | 시드 스크립트가 카탈로그를 DB에 넣는다 | test_api_seed.py::test_seed_loads_catalog_into_database |
| F-2.6 | 시드 CLI가 넣은 곡 수를 출력한다 | test_api_seed.py::test_main_prints_seed_count |
| F-2.7 | `GET /songs`가 시드된 곡을 반환한다 | test_api_songs.py::test_list_songs_returns_seeded_song |
| F-2.8 | `GET /songs/{id}`가 그 곡을 반환한다 | test_api_songs.py::test_get_song_by_id_returns_that_song |
| F-2.9 | 없는 곡 id는 404다 | test_api_songs.py::test_get_missing_song_returns_404 |

## F-3 Google OAuth 로그인

| ID | 동작 | 테스트 |
|---|---|---|
| F-3.1 | 세션 쿠키 없이 `/auth/me`는 401이다 | test_auth.py::test_me_without_session_cookie_returns_401 |
| F-3.2 | 유효한 세션 쿠키로 `/auth/me`는 사용자를 반환한다 | test_auth.py::test_me_with_valid_session_cookie_returns_user |
| F-3.3 | 깨진 쿠키는 401이다 | test_auth.py::test_me_with_malformed_cookie_returns_401 |
| F-3.4 | 없는 사용자의 토큰은 401이다 | test_auth.py::test_me_with_token_for_nonexistent_user_returns_401 |
| F-3.5 | 로그아웃은 세션 쿠키 삭제를 지시한다 | test_auth.py::test_logout_instructs_client_to_clear_session_cookie |
| F-3.6 | 구글 로그인은 OAuth 클라이언트로 리다이렉트한다 | test_auth.py::test_google_login_delegates_to_oauth_client_and_redirects |
| F-3.7 | 콜백은 새 사용자를 만들고 세션 쿠키를 심는다 | test_auth.py::test_google_callback_creates_new_user_and_sets_session_cookie |
| F-3.8 | 콜백은 기존 사용자를 중복 없이 재사용한다 | test_auth.py::test_google_callback_reuses_existing_user_without_duplicating |
| F-3.9 | 정상 구글 프로필을 받아들인다 | test_google_profile.py::test_parse_google_profile_accepts_well_formed_userinfo |
| F-3.10 | 이메일 없는 프로필은 502로 거부한다 | test_google_profile.py::test_parse_google_profile_rejects_missing_email |
| F-3.11 | dict가 아닌 프로필 응답을 거부한다 | test_google_profile.py::test_parse_google_profile_rejects_non_dict_payload |

## F-4 테스트 티어 강제

| ID | 동작 | 테스트 |
|---|---|---|
| F-4.1 | TestClient를 쓰는데 unit으로 표시된 파일은 수집 단계에서 실패한다 | test_test_tier_enforcement.py::test_testclient_test_marked_unit_fails_collection |
| F-4.2 | TestClient + integration 표시는 통과한다 | test_test_tier_enforcement.py::test_testclient_test_marked_integration_passes_collection |
| F-4.3 | 티어 마커가 없는 파일은 수집 단계에서 실패한다 | test_test_tier_enforcement.py::test_file_without_any_tier_marker_fails_collection |

## F-5 프론트엔드 (카탈로그 · 로그인)

카탈로그 화면은 M2에서 업로드 화면으로 교체된다(UI-2.5).

| ID | 동작 | 테스트 |
|---|---|---|
| F-5.1 | 레이아웃 내비가 카탈로그·로그인으로 연결된다 | layout.test.tsx — "links to the catalog and login pages" |
| F-5.2 | `getSongs`가 정상 응답을 곡 목록으로 파싱한다 | page.test.tsx — "returns the parsed song list when the response is ok" |
| F-5.3 | `getSongs`가 실패 응답에 상태 코드를 담아 던진다 | page.test.tsx — "throws with the status code when the response is not ok" |
| F-5.4 | 에러가 없으면 곡마다 행을 렌더한다 | page.test.tsx — "renders a row per song when there is no error" |
| F-5.5 | 에러가 있으면 표 대신 메시지를 렌더한다 | page.test.tsx — "renders the error message instead of a table when error is set" |
| F-5.6 | 인증 확인 전 로딩 상태를 보여준다 | login/page.test.tsx — "shows a loading state before the auth check resolves" |
| F-5.7 | 비로그인이면 구글 로그인 링크를 보여준다 | login/page.test.tsx — "shows a Google login link when not authenticated" |
| F-5.8 | 로그인 상태면 이메일과 로그아웃 버튼을 보여준다 | login/page.test.tsx — "shows the user's email and a logout button when authenticated" |
| F-5.9 | 로그아웃 클릭 시 로그인 링크로 돌아간다 | login/page.test.tsx — "logs out and reverts to the login link when the logout button is clicked" |
| F-5.10 | 카탈로그 화면이 실제 백엔드의 곡을 렌더한다 (e2e) | e2e/catalog.spec.ts |
| F-5.11 | 비로그인 시 로그인 화면에 구글 링크가 보인다 (e2e) | e2e/login.spec.ts |
