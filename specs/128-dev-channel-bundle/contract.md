# 128 계약

## 1. 출처값 (`src/setlister/catalog/models.py`)

`CatalogOrigin`에 마지막 멤버로 `CHANNEL = "channel"`을 더한다(순서: stream, seed, chart, artist, channel).
`recognition/extend.py`가 쓰는 문자열 `"channel"`과 같아야 한다. `catalog/build.py`의 집계는 모든 멤버를 세므로 `"channel": 0`이 더해진다.

## 2. 번들 해시 표 (`src/setlister/recognition/bundle.py`)

기존 `THRESHOLD`, `MODEL_COMMIT`, `MODEL_ID`, `FILE_HASHES`, `CATALOG_SHA256`, `verify_bundle`은 그대로 둔다.

```python
CLEWS_127_HASHES: Mapping[str, str] = MappingProxyType(
    {
        **FILE_HASHES,  # 같은 키 순서
        "references.npz": "ce5221e1aed8001321ef8465fc4788a2c7fd3c074afc52b5fe50decb1207ffe1",
        "catalog.json": "682fbb7476f9e79a09d611fff21f5880d230df56a3c7bed5cd219c59c7ff4ab2",
    }
)
BUNDLE_HASHES: Mapping[str, Mapping[str, str]] = MappingProxyType(
    {"clews-069": FILE_HASHES, "clews-127": CLEWS_127_HASHES}
)
SUGGESTION_CONFIDENCE = 0.70


def bundle_hashes(root: Path) -> Mapping[str, str]:
    # BUNDLE_HASHES[root.name]; 없으면 ValueError(f"Unknown recognition bundle: {root.name}")

def verify_named_bundle(root: Path) -> None:
    # verify_bundle(root, bundle_hashes(root))

def bundle_catalog_sha256(bundle: str | None) -> str | None:
    # 빈 값·None → None. Path(bundle).name이 BUNDLE_HASHES에 없으면 None. 있으면 그 표의 "catalog.json".
```

- `service.open_song_recognition`은 `verify=verify_named_bundle`을 넘긴다.
- 런타임은 이미 `verify`의 예외를 `bundle_invalid`로 기록한다(바꾸지 않는다).

## 3. MLflow catalog 해시

- `TrackingConfig`에 마지막 필드 `catalog_sha256: str | None = None`을 더한다. `tracking/config.py`는 recognition을 import하지 않는다
  (`tests/test_recognition_facts.py`가 tracking ↔ recognition 의존을 금지한다). `load_tracking_config`는 바꾸지 않는다.
- `pipeline/live_tracking.py`의 `install_live_tracking`이 `config is None` 검사 뒤, hooks 줄 바로 앞에서
  `config = replace(config, catalog_sha256=bundle_catalog_sha256(environ.get(BUNDLE_ENV)))`로 채운다
  (`dataclasses.replace`, `setlister.recognition.bundle.bundle_catalog_sha256`, `setlister.recognition.service.BUNDLE_ENV`).
  새 import 3개는 `tests/live_tracking_fixtures.py`의 `LIVE_TRACKING_IMPORTS`에 더한다.
- `live_analysis_facts(..., catalog_sha256: str | None = None)` 키워드를 더하고, 모듈 상수 `CATALOG_SHA256` 대신 이 값을 쓴다
  (SUGGEST일 때만 넣는 기존 조건은 그대로).
- `LiveTracking.finished`는 `catalog_sha256=self._config.catalog_sha256`를 넘긴다.
- `install_live_tracking`의 `LiveTracking(config, runtime=runtime).hooks()` 줄은 바꾸지 않는다(`tests/live_tracking_fixtures.py`가 그 원문을 쓴다).

## 4. "확신 낮음" 기준

`api/schemas.py`의 `flag_low_confidence`는 `self.score < SUGGESTION_CONFIDENCE`(0.70)를 쓴다. 화면 문구·role은 바꾸지 않는다.

## 5. 배포

### 오버레이 `deploy/compose.recognition.yaml`
`clews-069` 세 곳(환경값·source·target)을 `${TRACKSYNC_RECOGNITION_BUNDLE:?set TRACKSYNC_RECOGNITION_BUNDLE}`로 바꾼다.
첫 줄 주석은 `# Dev only (specs/123, 128). release-compose.sh adds it with the newest installed bundle.`

### 선택 `deploy/gcp/release-compose.sh` (`test` 가지)
```bash
for name in clews-127 clews-069; do
    if [[ -d "$TRACKSYNC_STATE_DIR/recognition/$name" ]]; then
        export TRACKSYNC_RECOGNITION_BUNDLE=$name
        compose+=(-f deploy/compose.recognition.yaml)
        break
    fi
done
```
`production` 가지는 그대로.

### 설치 `deploy/gcp/install-recognition-bundle.sh`
- 사용법 `usage: $0 <staging-dir> [clews-069|clews-127]`. 두 번째 인자가 없으면 `clews-069`. 그 밖의 이름이거나 인자가 0개·3개 이상이면 사용법을 stderr에 쓰고 종료 코드 2.
- 이름마다 `sha256sum` 형식 표를 둔다. `clews-127` 표는 069 표에서 `references.npz`·`catalog.json` 두 줄만 2절 값으로 바꾼 것(같은 순서).
- `.new`·`.previous`·대상 경로는 `$base/.<name>.new`, `$base/<name>`, `$base/<name>.previous`.
- 그 밖의 동작(검사·권한·이동)은 그대로.

### 검사 `tests/check_recognition_release.sh`
기존 검사는 유지하고 더한다:
- `clews-127`만 있을 때 환경값·마운트 target이 `/opt/tracksync/recognition/clews-127`, source가 `$TRACKSYNC_STATE_DIR/recognition/clews-127`.
- 둘 다 있을 때 `clews-127`이 선택된다. `clews-069`만 있을 때는 기존 검사 그대로.
- 설치: `clews-127` 이름 + 깨진 staging → 종료 1, 대상 없음. 모르는 이름(`clews-999`)·인자 3개 → 종료 2.

## 6. Dev 설치 절차 (Claude, R6)

1. PC → VM 홈: `catalog.json`, `references.npz`(로컬 `E:/TrackSync/runtime/catalog127/clews-127`).
2. VM: staging = `clews-069`의 6개 파일 복사 + 새 2개. `sudo TRACKSYNC_STATE_DIR=/srv/tracksync-state bash deploy/gcp/install-recognition-bundle.sh <staging> clews-127`.
3. 128 커밋으로 수동 릴리스(build → release). 확인: 백엔드 환경값 `.../clews-127`, 새 분석 1건, MLflow catalog_sha256.
