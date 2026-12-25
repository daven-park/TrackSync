# 122 곡명 추천 로컬 서비스 연결 계약

093 contract 1·2절(`recognize_candidates`·`RecognitionPolicy`·`SongRanker`), 095 contract 1·2절(`RecognitionRuntime`·`RuntimeConfig`·`RuntimeStatus`),
100 contract 1·2절(`IsolatedSongRanker`·`spawn_child`·`release`)은 **그대로 쓰고 바꾸지 않는다.** 071 API·화면도 바꾸지 않는다.

## 1. 설정 — `src/setlister/recognition/service.py` (새 파일)

| 환경 변수 | 값 | 기본 |
|---|---|---|
| `SETLISTER_RECOGNITION_MODE` | `off` \| `suggest`. 그 밖의 값은 `ValueError(f"{MODE_ENV} must be 'off' or 'suggest', got {value!r}")` | 없음 = `off` |
| `SETLISTER_RECOGNITION_BUNDLE` | 번들 디렉터리 경로. 없거나 빈 문자열이면 `None` | 없음 |
| `SETLISTER_RECOGNITION_CHECKPOINT_RIGHTS` | 정확히 `true`일 때만 `True`(대소문자·공백 구분, `1`·`yes`·`True`는 False) | False |
| `SETLISTER_RECOGNITION_CATALOG_RIGHTS` | 위와 같다 | False |

```python
MODE_ENV = "SETLISTER_RECOGNITION_MODE"
BUNDLE_ENV = "SETLISTER_RECOGNITION_BUNDLE"
CHECKPOINT_RIGHTS_ENV = "SETLISTER_RECOGNITION_CHECKPOINT_RIGHTS"
CATALOG_RIGHTS_ENV = "SETLISTER_RECOGNITION_CATALOG_RIGHTS"
SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "scripts"  # 저장소의 scripts/


def verify_bundle(bundle: Path) -> None: ...          # scripts/recognition_bundle.verify_bundle에 위임
def load_bundle_ranker(bundle: Path) -> SongRanker: ...  # scripts/local_recognition.load_suggest_ranker에 위임(자식 안에서 불림)


def open_song_recognition(
    environ: Mapping[str, str], *, start_child: ChildStarter = spawn_child
) -> RecognitionRuntime | None: ...
```

- `open_song_recognition`
  - 모드가 `off`(또는 없음)면 `None`. 아무것도 만들지 않고 로그도 없다.
  - `suggest`면 `isolated = IsolatedSongRanker(load_bundle_ranker, start_child=start_child)`(100 기본 `IsolationLimits`)와
    `RecognitionRuntime(RuntimeConfig(mode=SUGGEST, bundle=..., checkpoint_rights_confirmed=..., catalog_rights_confirmed=...), verify=verify_bundle, load=isolated.start, release=isolated.close)`를 만든다. `top_k`·`window_timeout_seconds`는 095 기본(3, 30초).
  - `prepare()`를 부르지 않는다. 자식은 첫 `prepare()`에서만 생긴다(100 그대로).
- `verify_bundle`·`load_bundle_ranker`
  - `SCRIPTS_DIR` 문자열이 `sys.path`에 없으면 **끝에 한 번** `append`하고 `importlib.import_module("recognition_bundle"|"local_recognition")`의 같은 이름 함수를 부른다. 정적 import·`# type: ignore`·`cast`·`Any` 표기는 쓰지 않는다(반환은 `ranker: SongRanker = ...`로 받는다).
  - import 실패를 잡지 않는다. 095가 검증 예외는 `bundle_invalid`, 로드 예외는 `load_failed`로 바꾸고 추천만 끈다.
  - `load_bundle_ranker`는 모듈 최상위 함수다(spawn 자식이 이름으로 가져온다). 자식 안에서도 같은 `sys.path` 보강이 일어난다.
- 이 모듈은 `setlister.api`·`setlister.ingest`·torch·numpy를 import하지 않는다.

## 2. 앱 수명주기 — `src/setlister/api/main.py`

`lifespan`에서 `Base.metadata.create_all` 뒤, `recover_on_startup()` **앞**에
`pipeline.SONG_RECOGNITION = open_song_recognition(os.environ)`를 둔다(재처리되는 작업도 같은 경로를 탄다).
`finally`에서 추적 종료 뒤 `if runtime is not None: runtime.close()`, 그리고 `pipeline.SONG_RECOGNITION = None`.
`ValueError`(잘못된 모드)는 그대로 올라가 서버가 시작하지 않는다.

## 3. finalize 연결 — `src/setlister/ingest/pipeline.py`

```python
SONG_RECOGNITION: RecognitionRuntime | None = None  # 앱 lifespan이 설치한다(specs/122). 기본 None
```

`finalize_source`의 후보 재생성·청크 조회 뒤 분기:

| 조건 | 동작 |
|---|---|
| `LOCAL_RECOGNIZER is not None` | 지금 그대로 `_recognize_local_candidates`. 서비스 런타임은 보지 않는다 |
| `SONG_RECOGNITION is None` 또는 `status`가 `pending`·`ready`가 아님 | 지금 그대로(인식 없음, 커밋 1회) |
| `SONG_RECOGNITION.status in (PENDING, READY)` | 아래 두 단계 |

두 단계(켜진 경우만):

1. `session.commit()` — 병합된 구간과 새 후보. `source.status`는 아직 바꾸지 않았다(재시작 재처리 대상으로 남는다).
2. `_suggest_songs(session, source.id, runtime, chunks, candidates)`:
   ```python
   try:
       prepared = runtime.prepare()
       if prepared.ranker is not None:
           for track in candidates:
               recognize_candidates(session, prepared.ranker, prepared.policy, chunks, [track])
               session.commit()
   except Exception as error:
       session.rollback()
       logger.warning("Song suggestions stopped for source %d: %s", source_id, type(error).__name__)
   ```
   후보 하나씩 부르고 바로 커밋해서, 순위기가 도는 동안 미커밋 쓰기(=SQLite 쓰기 잠금)가 없다. 경고에는 클래스 이름만 남긴다(`exc_info` 없음).
3. 그 뒤는 지금과 같다: 끝 상태 결정, `notify_job_finished`, 음량, `session.commit()`, `timer._terminal()`, `remove_source_dir`, `timer._cleaned()`.

- 끝 상태·오디오 삭제는 2번의 결과와 관계없이 진행한다. 순위기 예외·`RecognitionTimeout`·자식 사망은 093이 `FAILED`로 세고, 준비 실패는 095가 `(None, OFF)`로 돌려준다.
- 재처리: 1번 뒤에 죽으면 source는 끝 상태가 아니고 오디오가 남아 `resume.py`가 `finalize_source`를 다시 부른다. `replace_candidate_tracks`가 제목 없는 후보와 그 추천을 지우고 다시 만들므로 중복이 없다. 제목 있는 트랙과 정정 기록은 보존된다(071·093 그대로).
- `RecognitionStats`는 이 스펙에서 기록·전송하지 않는다(범위 밖).

## 4. 로컬 사용 예 (문서용, 테스트 아님)

```bash
SETLISTER_RECOGNITION_MODE=suggest \
SETLISTER_RECOGNITION_BUNDLE=/path/to/recognition-bundle \
SETLISTER_RECOGNITION_CHECKPOINT_RIGHTS=true \
SETLISTER_RECOGNITION_CATALOG_RIGHTS=true \
uv run uvicorn setlister.api.main:app --workers 1
```

번들은 095 contract 4절 형식(사용자가 준비, `verify_bundle` 해시 8개). 로드에는 `ml` 그룹과 nnAudio·einops·omegaconf가 설치돼 있어야 한다. 없으면 `load_failed`로 추천만 꺼지고 분석은 정상 끝난다.
