---
id: "128"
title: Dev 확장 번들 반영 — clews-127 선택·고정, "확신 낮음" 기준 0.70
status: In Progress
milestone: Post-MVP
domains: [ML, UI]
prd: [FR-15, NFR-10]
depends_on: ["123", "127"]
---

# 128 — Dev에 확장 번들(clews-127) 반영

브랜치 `feature/song-suggestions`. Dev 한정(운영 `production` 가지는 바꾸지 않는다).

## 배경

127에서 지난 방송 2편 셋리스트로 비교 목록을 408곡 → 478곡(`clews-127`)으로 늘렸다. 작업 3 방송(정답 87곡) 로컬 측정에서
1위 3 → 7곡, Top 3 4 → 8곡이었다. 점수 0.70 이상만 "확신 높음"으로 보면 정답 9 / 오답 0, 지금 기준 0.58이면 정답 12 / 오답 9였다.

Dev 반영을 막는 것:
- 서비스는 `clews-069`의 파일 해시 하나만 고정한다(`bundle.FILE_HASHES`). 새 번들은 검사에서 거절된다.
- 새 곡의 출처값 `"channel"`이 `CatalogOrigin`에 없어서 실제 로더(`ClewsSongRanker`)가 catalog.json을 거절한다(127 로컬 측정은 별도 평가기라 드러나지 않았다).
- 배포 오버레이와 설치 스크립트가 `clews-069` 이름에 묶여 있다.
- MLflow 기록의 `catalog_sha256`이 069 값으로 고정돼 있다.

## 사용자 결정 (2026-12-28)

- "확신 낮음" 기준을 0.58에서 **0.70**으로 올린다(근거는 방송 1편, 측정 기록과 함께 남긴다).
- 번들은 GCS를 거치지 않는다. 바뀐 2개 파일(`catalog.json`, `references.npz`)만 PC → VM으로 복사하고, 나머지 6개는 VM의 `clews-069`에서 가져와 설치한다.

## 요구사항

- R1 `CatalogOrigin`에 `CHANNEL = "channel"`을 더한다. 127 번들의 catalog.json을 실제 로더 규칙(`CatalogEntry`)이 받아들인다.
- R2 서비스는 번들 디렉터리 이름으로 해시 표를 고른다: `clews-069` → 기존 `FILE_HASHES`, `clews-127` → 새 표. 모르는 이름은 검사 실패(`bundle_invalid`).
- R3 MLflow의 `recognition.catalog_sha256`은 실제로 쓴 번들의 catalog.json 해시다.
- R4 API의 `lowConfidence`는 점수 < 0.70일 때 true다. 연구 스크립트의 `THRESHOLD`(0.5815…)는 그대로 둔다.
- R5 Dev 릴리스는 `clews-127`이 있으면 그것을, 없고 `clews-069`가 있으면 그것을 붙인다. 둘 다 없으면 OFF. 설치 스크립트는 번들 이름을 받는다.
- R6 Dev에 설치·릴리스하고 화면과 MLflow로 확인한다. 롤백은 `clews-127`을 `clews-127.off`로 바꾸고 다시 릴리스하는 것(069로 돌아감).

## 수락 기준

- AC-1 (R1) `CatalogEntry(origin="channel")`이 검증된다. 카탈로그 빌드 집계에 `channel: 0`이 나온다.
- AC-2 (R2) `verify_named_bundle`이 이름별 표로 검사하고, 모르는 이름이면 `ValueError("Unknown recognition bundle: <name>")`. 서비스가 이 함수를 쓴다.
- AC-3 (R3) 번들 환경값이 `.../clews-127`이면 기록의 catalog_sha256이 127 해시, 없거나 모르는 이름이면 None.
- AC-4 (R4) 0.69 → lowConfidence true, 0.70 → false.
- AC-5 (R5) `tests/check_recognition_release.sh`가 127 우선·069 대체·OFF·설치 이름 인자를 검사하고 통과한다.
- AC-6 백엔드 전체 테스트 통과, 커버리지 100%.
- AC-7 (R6) Dev: 백엔드 `ready`, 새 분석 1건의 추천에 127 곡이 나올 수 있고, MLflow catalog_sha256이 127 값이다.

## Dev 반영 기록 (2026-12-29)

- 바뀐 2개 파일만 VM으로 복사하고 VM의 `clews-069` 6개 파일과 합쳐 `install-recognition-bundle.sh <staging> clews-127`로 설치했다. 8개 SHA 모두 OK.
- 릴리스 `414dbc9`: 오버레이가 `clews-127`을 골랐다. 컨테이너 5개 healthy, `/api/health` 200.
- 백엔드 컨테이너 안에서 `verify_named_bundle` 통과, catalog 478곡, catalog 해시 `682fbb74…`.
- 로컬에서 실제 로더로 같은 번들을 읽어 OHAYO MY NIGHT 0.91·깊은 밤을 날아서 0.88을 재현했다.
- 남은 확인: 다음 분석 1건에서 런타임 `ready`, 추천에 127 곡, MLflow `recognition.catalog_sha256 = 682fbb74…`.
