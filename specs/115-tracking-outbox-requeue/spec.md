---
id: "115"
title: 멈춘 outbox 행 하나를 백업 뒤 다시 대기열로 (오프라인 requeue CLI, 삭제·finalize·네트워크 없음)
status: Draft          # 2026-12-23 설계(Claude). D1~D12·K1~K8 총괄 승인 대기. 승인 전 구현 금지
milestone: Post-MVP
domains: [ING]
prd: [NFR-04, NFR-10]
depends_on: ["099", "101", "105", "106", "114"]
---

# 115 멈춘 outbox 행 하나 requeue (Z6-Ops 2단계, 114 FO-1)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `fd28878`(114 Done).
> 정의 출처: 114 spec FO-1(`outbox_requeue --outbox PATH --key KEY --confirm`, `state=stopped`만, `user_version==2` 먼저 확인·`ensure_outbox_schema` 없음, 실행 전 백업, `artifacts_absent`·`artifacts_corrupt` 기본 거절, `artifacts_unsupported_version`은 디코더 배포 뒤만, 운영 실행은 G-Z6),
> 099 contract 5절(`requeue` 값)·8절 Z6-Ops, 099 tasks T4 "남는 위험"(`requeue`가 `create_attempts`를 0으로 돌리고 `identity`를 남김), 099 `sender._identify`(검색 → 정착 → 생성 3회 한도),
> 101 contract G-Z5·G-Z6, 105 spec Q5·R4(스풀은 `finalize`만 지움), 106 contract "복구"·spec AC-7·후속 조건 C2, 114 contract 2절(경로 이스케이프)·5절(`--outbox` 반복 거절)·관찰 1~4. 실제 `tracking/outbox.py`·`sender.py`·`lifecycle.py`.
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·선행 스펙 문서는 바꾸지 않았다.
> **115는 행 하나의 `stopped → pending`만 한다. 삭제·`finalize`·스풀 수정·자동 정리·전송자·네트워크·앱 시작·활성화 없음.** 106 C2와 101 G-Z5는 닫힌 채다.

## 배경

114로 멈춘 행의 키·이유·식별 상태·스풀 유무를 파일을 바꾸지 않고 볼 수 있다. 그 행을 다시 보내려면 지금은 099 `TrackingOutbox.requeue`를 파이썬에서 직접 불러야 한다.
그 경로는 (1) 제품 엔진이 없는 파일을 만들거나 delete 모드 파일을 WAL로 바꾸고(114 관찰 1), (2) 백업이 없으며, (3) `state='stopped'`만 보고 이유·식별 상태를 보지 않아
**중복 Run을 만들 수 있는 행이나 C2 결정을 앞당기는 행까지** 되살린다(아래 관찰 4·6).
115는 **명시한 outbox 하나·키 하나·`--confirm`**으로, 안전하다고 보인 이유만, **검증된 SQLite 백업을 만든 뒤**, 099 `requeue`와 같은 값으로 그 행 하나를 되돌리는 CLI를 만든다.

### 실제 코드 대조 (합성 임시 파일만, 제품 미수정)

저장소 밖 scratchpad `p115/probe.py`·`probe_delete.py`(로그 `probe.log`·`probe_delete.log`)로 확인했다. 시드는 114 도우미 `seed_inspection_outbox`(합성). 실제 DB·outbox·`data/`·`.env`·네트워크 없음. Python 3.12.10, SQLite 3.49.1.

1. **파일 복사는 백업이 아니다.** 쓰는 쪽이 열린 채 `-wal`에만 커밋한 변경(4152 B)은 `shutil.copyfile(본 파일)` 사본에 없다(`updated_ms` 4001 → 사본 4000).
   별도 `mode=ro` 연결의 `Connection.backup()`은 같은 순간 그 커밋을 포함하고 `integrity_check` `ok`·`user_version` 2·표별 행 수(6·2·2)가 원본과 같다.
2. **백업 파일의 저널 모드.** 원본 첫 페이지가 그대로 복사되어 백업도 `wal`이다. 그대로 두면 백업을 여는 것만으로 `-shm`·`-wal`이 생긴다. 백업 연결에서 닫기 전 `PRAGMA journal_mode=DELETE`(→ `delete`)로 바꾸면 백업은 파일 하나이고, 다시 열어도 보조 파일이 없다.
3. **쓰기 연결 자신으로는 백업하지 않는다.** `BEGIN IMMEDIATE`를 잡은 연결에서 `rw.backup(dst)`를 부르면 끝나지 않는다(첫 실행 faulthandler 40초 시한에서 그 줄). 백업은 별도 읽기 연결로 한다(D5).
4. **확인과 쓰기 사이의 변화(TOCTOU).** 이유 `permanent`를 확인한 뒤 다른 연결이 같은 행을 `create_unconfirmed_limit`·`create_unconfirmed`로 바꿔도 099 `requeue`는 `True`를 돌려준다(조건이 `state='stopped'`뿐).
   같은 갱신에 확인한 값(`stop_reason`·`identity`·`updated_ms`·`attempts`·`create_attempts`)을 조건으로 더하면 바뀐 행에서 `rowcount` 0이다.
   계약 4절의 조건부 `UPDATE`를 099 `TrackingOutbox.requeue`와 같은 `now_ms`로 쌍둥이 파일에 돌리면 세 표 전체 덤프가 같다(값 의미 같음).
5. **열기·잠금.** `mode=rw` URI는 없는 파일을 만들지 않는다(`unable to open database file`, 파일 없음). delete 모드 파일을 `mode=rw`로 열고 트랜잭션을 돌려도 헤더 바이트 18·19가 `[1, 1]` 그대로이고, 제품 엔진 `snapshot` 한 번은 `[2, 2]`(WAL)로 바꾼다.
   다른 연결이 쓰기 잠금을 쥐면 우리 `BEGIN IMMEDIATE`는 시한(0.2초 시험) 뒤 `database is locked`로 끝나고, 우리가 쥐면 다른 쓰는 쪽이 같은 오류다.
   delete 모드에서도 우리가 RESERVED를 쥔 동안 별도 읽기 연결의 백업은 끝나고, 그 뒤 갱신·커밋이 되며 백업에는 갱신 전 값이 남는다.
   반대로 delete 모드에서 다른 연결이 읽기 트랜잭션(SHARED)을 쥐고 있으면 우리 `COMMIT`이 `database is locked`이고 `in_transaction`이 참으로 남는다. `ROLLBACK` 뒤 행은 `stopped` 그대로다(`probe_commit.py`).
6. **중복 Run 위험은 `identity`에 있다.** `sender._identify`는 `run_id`가 없으면 먼저 `find_runs`(태그 검색)를 하고, 못 찾으면 `identity=create_unconfirmed`일 때만 정착 시간(600초)·`create_attempts >= 3` 한도를 본 뒤 다시 `create_run`한다.
   099 `requeue`는 `create_attempts`를 0으로 돌리고 `identity`·`create_since_ms`는 남긴다(099 tasks T4 "남는 위험"). 멈춘 지 오래된 행은 정착 시간이 이미 지났으므로 **되살리면 생성 3회가 새로 생긴다** —
   앞선 생성이 실제로 성공했는데 검색이 못 찾는 상황(그래서 멈춘 것)이면 중복 Run이 최대 3개 더 생긴다. `create_unconfirmed_limit`은 늘 이 상태이고, `permanent`·`attempts_exhausted`도 생성 도중 멈췄으면 같은 상태다.
7. **스풀이 있는 행은 C2를 앞당긴다.** 101 `open_tracking_runtime`의 기본은 `artifact_uploads=False`(업로더 `None`)이고, 업로더가 없으면 `finalize`가 스풀을 올리지 않고 지운다(105 spec 46행·contract 9절).
   스풀이 남은 행을 되살리면 앱의 전송자가 **artifact 없이 끝내고 스풀을 지울 수 있다** — 이것은 106 C2("artifact 없이 끝내기", 사용자 결정 대기)다. CLI는 오프라인이라 앱 설정을 알 수 없다.
8. **덮어쓰기·별칭.** `open(path, "xb")`(O_CREAT|O_EXCL)는 있는 이름에서 `FileExistsError`다. 원본에 하드 링크를 하나 걸면 `st_nlink` 2다(다른 이름으로 같은 파일을 여는 쪽은 `-wal` 이름이 달라 잠금·WAL을 공유하지 않는다).
   이 Windows 계정은 심볼릭 링크를 만들 권한이 없어(`OSError`) 링크 반례는 Linux·권한 있는 환경의 테스트(`skipif`)로 둔다. 대소문자만 다른 철자도 같은 파일이다(`samefile` 참) — 인자 반복은 값과 관계없이 거절한다(D2).
9. **불완전한 백업.** 백업 바이트를 반으로 자른 파일은 `PRAGMA integrity_check`에서 `database disk image is malformed`(`sqlite3.DatabaseError`)다. 검증은 연결을 `finally`로 닫아야 한다 — 닫지 않으면 Windows에서 파일이 잠겨 임시 폴더 정리가 실패했다.
10. **`VACUUM INTO`는 대안이지만 쓰지 않는다.** 있는 파일에는 `output file already exists`로 거절하지만 빈 파일은 받고, 트랜잭션 안에서는 `cannot VACUUM from within a transaction`이다. 페이지 복사가 아니라 다시 쓴 파일이다(D5 대안).

## 범위와 완료 조건

T1~T5로 끝난다. 바꾸는 제품 파일은 새 모듈 하나다.

- `src/setlister/tracking/outbox_requeue.py` — 인자·경로 관문, 쓰기 연결 열기, 자격 판정, 백업·검증, 조건부 requeue, CLI(`python -m setlister.tracking.outbox_requeue`).

테스트는 새 파일 `tests/outbox_requeue_fixtures.py`(도우미)·`tests/test_outbox_requeue_open.py`·`tests/test_outbox_requeue_policy.py`·`tests/test_outbox_requeue_backup.py`·`tests/test_outbox_requeue_apply.py`·`tests/test_outbox_requeue_cli.py`(모두 integration, 임시 파일 DB)다.
합성 outbox만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다. **운영 outbox에서 실행하는 것은 완료 조건이 아니다(G-Z6).**

바꾸지 않는 것: 새 파일 밖의 `src/setlister/tracking/*`(`outbox.py`·`outbox_inspect.py`·`sender.py`·`lifecycle.py`·`spool.py`·`rest.py` 포함), `src/setlister/pipeline/*`, `api/*`·`ingest/*`·`db/*`, `scripts/*`,
기존 테스트·도우미(`tests/outbox_inspect_fixtures.py`·`tests/tracking_spool_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/backfill_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, `pyproject.toml`·`uv.lock`·`deploy/`·`docs/`·`specs/README.md`.

## 사용자 스토리

- 운영자로서 114로 본 멈춘 행 **하나**를, 원인을 고친 뒤, 실수로 다른 행·다른 파일을 건드리지 않고 다시 대기열에 넣고 싶다.
- 운영자로서 되돌리기 전에 **그 순간의 outbox 전체를 검증된 백업**으로 남겨, 잘못되면 되돌릴 수 있길 원한다.
- 사용자로서 다시 보내기가 MLflow에 **중복 Run**을 만들거나, 아직 정하지 않은 "artifact 없이 끝내기"(C2)를 몰래 일으키지 않길 원한다.

## 요구사항

- R1 (인자, D1·D2). `--outbox PATH --key KEY --confirm` 셋만, 각각 정확히 한 번. 반복(같은 값·다른 철자 포함)·빠짐·모르는 옵션·`--help`·축약·URL 형식 경로·형식 틀린 키는 **파일에 닿기 전** `usage`(64)다. 환경 변수·추적 설정(salt)을 읽지 않는다.
- R2 (경로, D3). 실제 파일만 받는다. 마지막 구성 요소가 심볼릭 링크이거나 `st_nlink != 1`이면 `path_refused`다. 없는 경로·폴더·DB 아닌 파일은 `outbox_unavailable`이고 파일을 만들지 않는다. `mkdir`·`resolve_outbox_path` 없음.
- R3 (스키마, D4). `user_version == 2`이고 계약 3절 열이 모두 있을 때만 진행한다. 그 밖은 `unsupported_schema`. 어떤 경우에도 이전·생성·`journal_mode` 변경을 하지 않는다(제품 엔진·`ensure_outbox_schema`·`TrackingOutbox` 없음).
- R4 (자격, D6·D7·D8). 행이 없으면 `not_found`, `state != 'stopped'`이면 `not_stopped`. `stop_reason`이 `permanent`·`attempts_exhausted`가 아니면 `reason_not_allowed`,
  `identity`가 `resolved`·`unresolved`가 아니면 `identity_unconfirmed`, 스풀 행이 있으면 `spool_present`. 저장값이 어긋나면(키·정수 형식, `resolved`인데 `run_id` 없음 등) `invalid_stored_data`. **거절은 백업을 만들지 않는다.**
- R5 (백업, D5·D9). 바꾸기 전에 같은 폴더에 `tracking-outbox-requeue-<key>-<now_ms>.sqlite3`를 만든다: 배타 생성한 `.partial`에 별도 읽기 연결의 SQLite 백업 API(WAL 커밋 포함, 한 번에) → `journal_mode=DELETE` → 닫기 → 읽기 전용으로 다시 열어 `integrity_check`·`user_version`·표별 행 수·대상 행 확인 값 검증 → 하드 링크로 최종 이름(덮어쓰기 없음) → `.partial` 이름 해제.
  어느 단계든 실패하면 outbox를 바꾸지 않고 `backup_failed`다. 최종 이름·`.partial`·그 보조 파일 이름이 이미 있으면 시작하지 않는다.
- R6 (원자성·오래된 상태, D6·D10). 백업 뒤 `BEGIN IMMEDIATE`(시한 2초) 안에서 행을 다시 읽어 백업에서 확인한 값과 같고 R4를 다시 통과할 때만, 계약 4절 조건부 `UPDATE`(099 `requeue`와 같은 값) 한 문장을 실행하고 `rowcount == 1`이면 `COMMIT`한다.
  값이 바뀌었거나 `rowcount != 1`이면 `ROLLBACK`·`stale_state`(백업은 남는다). 잠금을 못 얻거나 커밋이 잠금으로 실패하면 `ROLLBACK`·`outbox_busy`. 다른 행·사건·스풀은 바뀌지 않는다.
- R7 (출력, D11). stdout에 `canonical_json` JSON 하나(계약 5절). 성공은 키·이전 이유·식별 상태·시도·`updated_ms`·`requeued_at_ms`·백업 파일 이름(경로 없음). 거절은 이유 코드·`mutated: false`(백업이 남았으면 그 이름). 경로·salt·태그·본문·예외 문구 없음, stderr 빔.
- R8 (무네트워크·무시작, D12). 새 모듈은 계약 1절 import만 쓴다. 전송자·REST 클라이언트·수명주기·앱 시작 없음. 소켓을 막아도 성공한다. 시계는 `requeue`의 `now_ms`와 백업 이름에만 쓰고 시험에서는 주입한다.

## 수용 기준

- AC-1 (R1, R2, R8). 사용법 표(계약 6.2)가 모두 64이고 파일·연결을 열지 않는다(반복은 같은 경로·다른 철자·다른 경로 모두). 없는 경로·폴더·DB 아닌 파일은 6이고 파일이 생기지 않는다.
  하드 링크가 걸린 outbox는 8이고 바뀌지 않는다(심볼릭 링크는 만들 수 있는 환경에서만, `skipif`). 특수 문자 경로가 이스케이프되어 열리고, delete 모드 파일 헤더가 그대로다. 모듈 import 집합이 계약 1절과 같다(`ast`).
- AC-2 (R3, R4). 이유 7개 × 식별 3개 × 스풀 유무, 모르는 이유·식별, `pending`·`finalized`·없는 키, 버전 1·3, 표·열 없음, 변조 값이 계약 6.3 표의 거절 코드대로이고, **모든 거절에서 outbox 지문이 같고 백업 파일이 없다.**
- AC-3 (R5). 쓰는 쪽이 열려 `-wal`에만 커밋이 있어도 백업이 그 값을 담고(반례: 파일 복사는 놓침), 백업은 `delete` 모드 단일 파일·`integrity_check ok`·행 수 같음이다.
  최종 이름·`.partial`·보조 파일 이름이 미리 있으면 14이고 그 파일이 그대로다. 백업 API 실패·검증 실패(잘린 파일·행 수 불일치 주입)는 14이고 outbox가 그대로다.
- AC-4 (R6). 허용 행 하나만 `pending`이 되고 결과가 099 `TrackingOutbox.requeue` 쌍둥이와 세 표 전체가 같다(행 값·사건·스풀). 백업에는 바꾸기 전 값이 있다.
  백업 뒤·잠금 전에 다른 연결이 행을 바꾸면(이유 변경·다른 requeue·재멈춤) 15이고 outbox는 그 변경만 담는다. 백업 뒤 다른 연결이 쓰기 잠금을 쥐고 있으면 7이고 outbox는 그대로, 백업은 남고 출력에 그 이름이 있다. delete 모드에서 읽는 쪽이 SHARED를 쥐어 커밋이 막히면 7이고 바뀌지 않는다.
- AC-5 (R7, R8). CLI가 계약 5절 종료 코드표대로 끝나고 stdout JSON 하나·stderr 빔이다. 소켓을 막아도 성공하고, `SETLISTER_TRACKING_OUTBOX_PATH`가 다른 outbox를 가리켜도 그 파일은 바뀌지 않는다. 출력에 경로·`SECRET`·`PATH_TOKEN`이 없다. 같은 입력·같은 시계면 같은 바이트다.

## 결정 (총괄 승인 대기 — 아래 권고가 이 설계의 기본값)

| ID | 질문 | 권고 | 대안 | 영향 태스크 |
|---|---|---|---|---|
| D1 | 모듈·명령 | **`setlister.tracking.outbox_requeue` 새 모듈 하나**, `sqlite3`만(SQLAlchemy 엔진 없음), `python -m …`. 진입점 등록 없음 | (a) `outbox_inspect`에 `--requeue` 추가 — 114 D10 "바꾸는 옵션 없음"·AC-4를 깸 · (b) `outbox.py`에 메서드 — 엔진이 파일을 만들고 바꿈(관찰 5) | T1~T5 |
| D2 | 인자 | **`--outbox`·`--key`·`--confirm` 각 정확히 한 번**(반복은 값 비교 없이 거절, 114 5절 규칙을 셋 모두로). `--confirm` 없으면 64(미리보기는 114가 맡음) | `--dry-run` 추가 — 114와 겹치고 출력 규칙이 둘이 됨 | T1·T5 |
| D3 | 경로 별칭 | **마지막 구성 요소 심볼릭 링크 거절·`st_nlink == 1`만**, 확인한 `resolve(strict=True)` 경로로 연다 | (a) `resolve() == absolute()` 요구 — 상위 폴더 링크·대소문자·8.3 이름까지 거절해 정상 경로도 막힘 · (b) 검사 없음 — 하드 링크 별칭으로 `-wal`이 갈라짐(관찰 8) | T1 |
| D4 | 스키마 | **`user_version == 2`만**(v1은 스풀 표가 없어 이전이 필요, 이전은 쓰기). 열 존재 확인 | v1 허용 — 이전 없이 쓰면 다음 앱 시작이 이전할 때까지 혼합 상태 | T2 |
| D5 | 백업 방식 | **별도 `mode=ro` 연결의 `Connection.backup(dst)`(한 번에, `pages=-1`) → `journal_mode=DELETE` → 읽기 전용 재검증**(관찰 1~3·9) | (a) 파일 복사 — WAL 커밋을 놓침 · (b) `VACUUM INTO` — 빈 파일을 받고 다시 쓴 파일(관찰 10) · (c) 쓰기 연결에서 `backup` — 끝나지 않음 | T3 |
| D6 | 잠금 순서 | **백업은 잠금 밖, 바꾸기는 잠금 안에서 백업 값 재확인**. 잠금 구간은 재확인·`UPDATE`·`COMMIT`뿐 | 잠금을 쥔 채 백업 — 백업(스풀 최대 8 MiB × 행 수)이 2초를 넘으면 앱의 기록기가 `database is locked`로 기록을 잃음(099 7절 기록기는 예외를 낮춤, 관찰 5) | T3·T4 |
| D7 | 허용 이유 | **`permanent`·`attempts_exhausted`만.** `payload_invalid`(같은 입력이면 같은 `BatchLimitError`), `create_unconfirmed_limit`(관찰 6), `artifacts_absent`·`artifacts_corrupt`(106 AC-7 다시 멈춤, 수리·폐기는 C2), `artifacts_unsupported_version`(오프라인에서 디코더 배포를 증명할 수 없음), 모르는 값은 거절 | (a) 099처럼 모든 `stopped` — 중복 Run·C2 위험 · (b) `--allow-reason` 옵션 — 배정한 인자 밖, 위험 판단을 운영자 입력에 맡김 | T2 |
| D8 | 식별·스풀 조건 | **`identity`는 `resolved`·`unresolved`만**(이유와 무관하게 `create_unconfirmed` 거절, 관찰 6). **스풀 행이 있으면 거절**(관찰 7, G-Z5·C2 닫힘 동안) | (a) 스풀 허용 — 업로더 없는 앱이 artifact 없이 끝내고 스풀을 지움(C2) · (b) `create_unconfirmed`에서 `create_attempts`를 남기는 requeue — 099 의미 변경(K2) | T2 |
| D9 | 백업 위치·이름·보존 | **outbox와 같은 폴더, `tracking-outbox-requeue-<key>-<now_ms>.sqlite3`**(사용자 문자열 없음), `.partial` → 하드 링크 → `.partial` 이름 해제. 실패한 `.partial`은 지우지 않고 이름을 출력. 자동 정리 없음 | (a) `--backup PATH` 인자 — 배정한 인자 밖, 별칭 검사가 하나 더 · (b) 최종 이름에 바로 쓰기 — 불완전 파일이 완성본처럼 보임 · (c) 실패 시 지우기 — 삭제 금지 범위와 겹침 | T3 |
| D10 | 오래된 상태 | **조건부 `UPDATE`가 `stop_reason`·`identity`·`updated_ms`·`attempts`·`create_attempts`를 조건으로**(관찰 4), 잠금 안 재확인과 이중 | `--expect-updated-ms` 인자 — 114 출력과 맞춰 보는 낙관적 토큰. 배정한 인자 밖이라 후속(FO-3) | T4 |
| D11 | 출력·종료 코드 | 계약 5절 표(0, 4~15, 64). 거절에도 `mutated: false` | 114 코드 재사용만 — 거절 이유가 섞임 | T5 |
| D12 | 시계·환경 | **`time.time_ns() // 1_000_000`을 `main`의 주입 가능한 `clock_ms`로**, 환경 변수 없음 | 시계 없이 `updated_ms + 1` — 전송자가 `next_attempt_ms <= now`로 즉시 잡으므로 동작은 같지만 감사 시각이 틀림 | T5 |

## 계약 충돌 (선행 문서는 고치지 않음 — 총괄이 정리)

| ID | 충돌 | 근거 | 115의 처리(제안) |
|---|---|---|---|
| K1 | 099 8절 Z6-Ops "`TrackingOutbox.requeue`를 쓴다" ↔ 그 경로는 엔진이 파일을 만들고 바꾸며 확인 조건이 `state`뿐 | 관찰 4·5 | 메서드를 부르지 않고 **같은 값**을 조건부 `UPDATE`로 쓴다. 의미 동일은 쌍둥이 테스트로 고정(AC-4) |
| K2 | 099 `requeue`가 `create_attempts=0`·`identity` 유지(T4 "남는 위험 수용") ↔ 중복 Run 한도 | 관찰 6 | 099는 바꾸지 않고 115가 `create_unconfirmed`를 거절(D8) |
| K3 | 114 FO-1 "`artifacts_unsupported_version`은 디코더 배포 뒤 허용" ↔ 오프라인 CLI는 배포를 알 수 없음 | 114 FO-1, 106 spec 116행 | 115에서는 거절. 허용은 배포 확인 수단과 함께 후속(FO-1) |
| K4 | 114 FO-1이 스풀 조건을 말하지 않음 ↔ 업로더 없는 앱이 스풀을 지움 | 관찰 7, 105 contract 9절 | 스풀 행 거절(D8). G-Z5·C2 결정 뒤 다시 본다(FO-2) |
| K5 | 114 FO-4 "읽기 전용 열기 공통화는 세 번째 사용처가 생길 때" ↔ 115가 세 번째 이스케이프 사용처 | 114 FO-4 | 115는 같은 규칙을 `mode=rw`로 옮겨 쓰고(113·114 무수정) 공통화는 그대로 FO-4(총괄). 공통화를 먼저 하라면 115 앞에 별도 스펙 |
| K6 | 114 contract 1절 "`src/` 어디도 `outbox_inspect`를 import하지 않음"(T1·T4 테스트) ↔ 115가 `known_value` 등을 쓰고 싶음 | 114 6.2·6.5 | import하지 않는다. 필요한 작은 검사는 새 모듈에 둔다 |
| K7 | 101 G-Z6 백업 안내는 운영 절차 ↔ 115 백업은 행 단위 | 101 contract 206행 | 115 백업은 requeue 직전 복원점일 뿐, G-Z6 정기 백업을 대신하지 않는다 |
| K8 | 106 C2 범위 "`artifacts_*`·`permanent` 멈춘 행의 폐기·끝내기" ↔ 115가 `permanent`를 되살림 | 106 spec 149행 | 되살리기는 폐기·끝내기가 아니다. 스풀 없는 `permanent`만 허용하므로 C2 결정을 앞당기지 않는다(D8). 총괄 확인 필요 |

## 남는 위험 (승인 시 수용 대상)

- 허용 행도 원인이 그대로면 다시 멈춘다(403·신뢰할 수 없는 `artifact_uri` 등 → `permanent`). 피해는 시도 한 번과 `log_batch` 재전송(099 멱등)뿐이다.
- `unresolved` 행의 생성이 이전에 `transient`로 기록됐지만 서버에서 실제로 생겼다면 다시 검색이 못 찾을 때 중복이 생길 수 있다 — 099 전송자의 기존 위험이며 115가 늘리지 않는다(`find_runs` 먼저).
- 백업은 outbox 전체 사본이라 태그·스풀 본문 같은 민감 값을 같은 폴더·같은 권한으로 남긴다. 자동 정리가 없어 쌓인다(보존·정리는 FO-4·G-Z6).
- POSIX 폴더 `fsync`를 하지 않는다(Windows에서 시험할 수 없는 분기, 100% 커버리지). 전원 차단 시 최종 이름이 사라질 수 있으나 outbox 변경은 백업 뒤이므로 "백업 없는 변경"은 생기지 않는다 — 단 이름 항목 유실은 남는다.
- 앱이 실행 중이면 커밋 직후 앱의 전송자가 그 행을 보낸다(네트워크는 앱). 그 실행은 G-Z6 운영 절차다.

## 범위 밖 (후속)

| ID | 내용 | 막는 것 |
|---|---|---|
| FO-1 | `artifacts_unsupported_version` 허용(배포된 디코더 버전 확인 수단과 함께) | 총괄 |
| FO-2 | 스풀 있는 행 허용, 폐기·"artifact 없이 끝내기"·MLflow Run `FAILED`/`KILLED` | **106 C2 사용자 결정**, G-Z5 |
| FO-3 | `--expect-updated-ms`(114 출력과 맞춰 보는 토큰), 여러 키 일괄 | 총괄 |
| FO-4 | 백업 보존 기한·정리, 이스케이프 공통화(114 FO-4) | 총괄 |
| FO-5 | `create_unconfirmed` 행 복구(MLflow에서 Run을 사람이 확인한 뒤 `run_id` 지정 등) | 총괄, 네트워크 관문 |
| FO-6 | `deploy/README.md` 안내·Dev 컨테이너 실행·운영 outbox 실행 | **G-Z6** |
| FO-7 | 099 8절·114 FO-1·106 F3 표에 115 링크와 K1~K8 반영, `specs/README.md` | 총괄(공유 문서) |

## 결정 기록

- 2026-12-23 설계(Claude, 이 스펙): 모듈 하나, `sqlite3`만, 연결은 쓰기 하나·백업 읽기 하나·검증 읽기 하나. 새 pydantic 모델은 `RequeueArgs`·`RowGuard`·`TableCounts` 셋(보고서는 `canonical_json` dict), 새 Protocol·추상 클래스 없음.
- 2026-12-23 설계: 이 스펙은 106 C2를 결정하지 않고 101 G-Z5·G-Z6을 열지 않는다. 스풀 행·`artifacts_*`·`create_unconfirmed`를 거절해 C2·중복 Run과 무관한 행만 다룬다.

## 미결 사항

- D1~D12·K1~K8 총괄 승인. 특히 D7(허용 이유 둘), D8(스풀·`create_unconfirmed` 거절), D9(`.partial` + 하드 링크), K8(`permanent`와 C2 범위).
- 시작 조건: 승인 뒤 T1. 운영 outbox 실행은 G-Z6.
