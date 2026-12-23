---
id: "115"
title: 멈춘 outbox 행 하나를 백업 뒤 다시 대기열로 (오프라인 requeue CLI, 삭제·finalize·네트워크 없음)
status: Done           # 2026-12-24 spec-verify 통과(Claude). 설계·D1~D12·K1~K8 총괄 승인 2026-12-23(격리 구현, 106 C2 결정 아님, 운영 실행 G-Z6)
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

**승인 뒤·Planned 전 추가 probe** (2026-12-23, 저장소 밖 scratchpad `p115b/probe.py`·`child.py`, 로그 `p115b/probe.log`; 새 임시 폴더의 합성 파일만, 실제 DB·outbox·네트워크 없음, Python 3.12.10, SQLite 3.49.1).
잠금 반례는 **12초 제한을 건 자식 프로세스**(`subprocess.run(timeout=12)`, probe 전용 — 제품·테스트는 서브프로세스를 쓰지 않음)에서 돌렸다.

11. **`Connection.backup()`은 잠금에서 끝나지 않는다.** CPython 루프는 `sqlite3_backup_step`이 `SQLITE_BUSY`·`SQLITE_LOCKED`면 `sleep`(0.25초) 뒤 무한히 다시 시도한다 — 연결의 `timeout=2.0`은 한 단계의 대기만 묶는다.
    delete 모드 outbox를 다른 연결이 `BEGIN EXCLUSIVE`로 쥐거나, WAL outbox를 다른 연결이 `locking_mode=EXCLUSIVE`로 쓴 채 두면, 일반 `src.backup(dst)`는 **두 경우 모두 12초 제한에서 강제 종료**(돌아오지 않음).
    같은 조건에서 `progress` 콜백이 상태 `SQLITE_BUSY`(5)·`SQLITE_LOCKED`(6)에서 예외를 던지면 **3.19초·3.17초에 중단**된다(콜백이 받은 상태 `[5]`). 앱의 보통 모양(WAL, 다른 쓰는 쪽이 `BEGIN IMMEDIATE`를 쥠)은 막지 않는다: 0.03초 `DONE`(상태 `[101]`).
    자식 없이 같은 프로세스에서도 재현된다: 잠금을 `threading.Timer(6초)`가 풀게 하면 일반 백업은 6.12초 뒤 **성공**(잠금이 풀릴 때까지 기다림), 콜백 백업은 3.20초에 중단 — 이 모양이면 잘못된 구현도 테스트를 멈추게 하지 않고 시간·결과 단언에서 실패한다(계약 6.4).
12. **백업 전 단계는 이미 묶여 있다.** 같은 `BEGIN EXCLUSIVE` 아래 `mode=rw` 열기 + `SELECT count(*) FROM sqlite_master`는 3.25초에 `OperationalError: database is locked`(`sqlite_errorcode` 5)로 끝난다. 쓰기 쪽 `BEGIN IMMEDIATE`(0.3초 시한)도 묶여 있고 `in_transaction` 거짓이다.
13. **SQLite는 `.partial` 옆의 남은 보조 파일을 지운다.** `X.partial` 옆에 미리 둔 `X.partial-wal`(SQLite 아닌 바이트)·`X.partial-journal`(0 바이트 600개)은 백업·`journal_mode=DELETE` 전환 뒤 **둘 다 없어졌다**(오류 없음).
    전환 중에는 `X.partial-wal`·`X.partial-shm`이 잠깐 생기고(백업 직후 헤더가 `wal`), 닫은 뒤 `X.partial`만 남는다. 따라서 계약 4절 1단계의 이름 사전 검사가 "미리 있던 파일을 건드리지 않는다"의 유일한 보장이다(진짜 hot journal이면 지우는 대신 `.partial`에 되감는다).
    `mode=ro` 원본 연결은 outbox 옆에 `-wal`·`-shm`을 만들 수 있고 스스로 지우지 못한다 — 쓰기 연결 `db`가 백업 동안 열려 있다가 마지막에 닫혀야 정리된다(요청 순서 그대로).
14. **권한·배타 생성.** `Path.touch(mode=0o600, exist_ok=False)`는 `O_CREAT|O_EXCL`이라 두 번째 호출이 `FileExistsError`다. 이 Windows에서는 모드가 무시되어 `0o666`·쓰기 가능(백업 정상)이다. POSIX에서는 umask가 비트를 더 뺄 뿐이라 `0o600` 이하다.
    하드 링크한 최종 이름은 같은 파일이라 같은 모드이고, 이미 있는 최종 이름으로의 `hardlink_to`는 `FileExistsError`(기존 파일 그대로), `.partial` 해제 뒤 최종 이름 `st_nlink` 1이다.
15. **커밋 결과.** 성공한 `COMMIT` 뒤 `in_transaction` 거짓, `close()` 오류 없음, 다른 연결에서 행 `pending`. delete 모드에서 읽는 쪽이 SHARED를 쥐면 `COMMIT`은 0.41초(시한 0.3초)에 `SQLITE_BUSY`, `in_transaction` 참, `ROLLBACK` 뒤 행 `stopped` 그대로.
    pydantic `strict` 모델은 `StopReason` 필드에 문자열 `"permanent"`를 거절한다(`is_instance_of`) — 허용 집합 확인 뒤 `StopReason(...)`·`RunIdentity(...)`로 바꿔 넣는다(`StrEnum`이라 `"permanent" in frozenset({StopReason.PERMANENT})`는 참).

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
  어느 단계든 실패하면 outbox를 바꾸지 않고 `backup_failed`다. 최종 이름·`.partial`·그 보조 파일 이름이 이미 있으면 시작하지 않는다(미리 있던 파일은 지우지도 바꾸지도 않는다 — 관찰 13).
  원본이 잠겨 백업 단계가 `BUSY`·`LOCKED`이면 다시 시도하지 않고 묶인 시간 안에 `backup_failed`다(관찰 11, 계약 4절 `stop_on_busy`). 새 `.partial`(따라서 최종 이름)은 지원되는 곳에서 소유자만 읽고 쓴다(`0o600`, 관찰 14).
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
  다른 연결이 delete 모드 outbox를 `BEGIN EXCLUSIVE`로 쥐고 있으면 백업이 시한(계약 6.4) 안에 14이고 outbox가 그대로다. POSIX에서 새 백업의 그룹·기타 권한 비트가 0이다(Windows는 `skipif`).
- AC-4 (R6). 허용 행 하나만 `pending`이 되고 결과가 099 `TrackingOutbox.requeue` 쌍둥이와 세 표 전체가 같다(행 값·사건·스풀). 백업에는 바꾸기 전 값이 있다.
  백업 뒤·잠금 전에 다른 연결이 행을 바꾸면(이유 변경·다른 requeue·재멈춤) 15이고 outbox는 그 변경만 담는다. 백업 뒤 다른 연결이 쓰기 잠금을 쥐고 있으면 7이고 outbox는 그대로, 백업은 남고 출력에 그 이름이 있다. delete 모드에서 읽는 쪽이 SHARED를 쥐어 커밋이 막히면 7이고 바뀌지 않는다.
- AC-5 (R7, R8). CLI가 계약 5절 종료 코드표대로 끝나고 stdout JSON 하나·stderr 빔이다. 소켓을 막아도 성공하고, `SETLISTER_TRACKING_OUTBOX_PATH`가 다른 outbox를 가리켜도 그 파일은 바뀌지 않는다. 출력에 경로·`SECRET`·`PATH_TOKEN`이 없다. 같은 입력·같은 시계면 같은 바이트다.

## 결정 (2026-12-23 총괄 승인 — 아래 권고 그대로)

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

### 승인 뒤 명확화 (관찰 11~15, 운영 범위 넓힘 없음)

| ID | 내용 | 근거 | 계약 |
|---|---|---|---|
| E1 | 백업은 `src.backup(dst, progress=stop_on_busy)`: 상태가 `SQLITE_BUSY`·`SQLITE_LOCKED`면 `sqlite3.OperationalError`를 던져 백업을 끝내고 `backup_failed`(`.partial` 이름). 다시 시도·대기 반복 없음. 한 단계 대기는 연결 시한 2초가 묶고 측정 3.2초 | 관찰 11 | 4절 3단계, 6.4 |
| E2 | 백업 전 잠금(열기·자격 읽기)은 지금 계약대로 `outbox_unavailable`(6)이고 이미 묶여 있다(측정 3.25초). 새 거절 코드·분류 없음 | 관찰 12 | 2절, 4절, 6.2 |
| E3 | `.partial`은 `Path.touch(mode=0o600, exist_ok=False)`로 배타 생성(기존 `open("xb")` 대신). Windows에서는 모드가 무시되고 분기도 없다. 권한 단언은 POSIX만 | 관찰 14 | 4절 2단계, 6.4 |
| E4 | **신뢰하는 폴더 가정.** outbox 폴더는 운영자·앱 계정만 쓸 수 있다고 가정한다. 이름 사전 검사와 사용 사이, 검증과 하드 링크 사이, 경로 검사와 두 번째 열기(백업 원본) 사이에 다른 주체가 이름을 만들거나 바꾸는 것은 막지 않는다. 검증의 확인 값·행 수 비교는 우연한 교체를 잡지만 같은 내용의 사본은 구별하지 못한다 | 관찰 8·13 | 4절 "가정" |
| E5 | **남은 파일·같은 이름.** 미리 있는 최종 이름·`.partial`·그 `-journal`·`-wal`·`-shm`은 바꾸거나 지우거나 덮어쓰지 않고 거절(`backup_name` 없음). 이전 실패의 `.partial`은 그대로 남고, 다음 실행은 새 `now_ms`라 이름이 다르다. 같은 밀리초 충돌은 거절이고 다시 실행하면 된다. 정리는 FO-4 | 관찰 13·14 | 4절 1·2·5단계 |
| E6 | **커밋 뒤 결과.** `requeued`는 `COMMIT`이 돌아온 뒤에만이다. 커밋 뒤에는 거절을 만들지 않는다: `sqlite3.Error → 거절` 변환은 `try`의 `except`에만 있고 `db.close()`는 `finally`라, 커밋 뒤 닫기 오류는 거절(`mutated: false`)이 아니라 처리되지 않은 예외다(출력 쓰기 실패도 같음). 커밋 실패는 `in_transaction`이면 `ROLLBACK` 뒤 거절이고 행은 그대로다 | 관찰 15 | 4절 8·9단계, 6.5 |
| E7 | 최종 import 집합은 24개(`typing.NoReturn` 더함 — argparse `error` 재정의 반환형, 114와 같음). 단계별 정확한 집합은 계약 1절 표 | 114 `_InspectParser` | 1절 |
| E8 | `RowGuard`의 열거 필드는 허용 집합 확인 뒤 `StopReason(...)`·`RunIdentity(...)`로 바꿔 넣는다(strict가 문자열을 거절) | 관찰 15 | 3절 4단계 |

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
- 신뢰하는 폴더 가정(E4) 밖, 즉 다른 계정이 outbox 폴더에 쓸 수 있으면 이름 경합·`.partial` 교체를 막지 못한다. 그런 폴더에서 실행하지 않는 것은 G-Z6 운영 절차다.
- `COMMIT`이 `SQLITE_BUSY`·`LOCKED`가 아닌 입출력 오류로 실패하면 SQLite가 되돌렸다고 보고 `mutated: false`로 알린다. 커밋 지점 뒤의 드문 입출력 오류는 구별하지 못한다 — 114로 행을 다시 보면 확인된다.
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

- 2026-12-23 총괄 승인: D1~D12·K1~K8 권고 그대로, 격리 구현용. K8은 **스풀 없는 허용 `permanent` 행의 requeue만**이며 106 C2 결정을 뜻하지 않는다. 실제 실행 없음(G-Z6).
- 2026-12-23 Planned 전 확인(Claude): 관찰 11~15 probe, 명확화 E1~E8, 계약 1절 단계별 import 표·6절 추가 행, tasks 시작 조건. 새 사용자 결정·새 거절 코드·새 인자 없음.

## 검증 기록 (2026-12-24, Claude spec-verify)

- 커밋 범위: `f0cc281..6251e1d`(첫 구현 `67c642a`의 부모 ~ T5 검토 기록). 구현 커밋 `67c642a`(T1)·`8066f25`(T2)·`7f5dd71`(T3)·`75193fd`(T4)·`047d422`(T5), 각 태스크는 Claude 독립 검토 통과(결함 0건, tasks.md). 검증 시 작업 트리 깨끗함, 제품·테스트 변경 없음.
- `git diff --stat fd28878..HEAD`: 10개 파일 — 115 스펙 폴더 3개, `src/setlister/tracking/outbox_requeue.py`, `tests/outbox_requeue_fixtures.py`, `tests/test_outbox_requeue_{open,policy,backup,apply,cli}.py`뿐. "수정 파일이 아닌 것"(`outbox.py`·`outbox_inspect.py`·`sender.py`·`lifecycle.py`·`pyproject.toml`·`uv.lock`·`docs/`·`deploy/`·기존 테스트) 변경 0건, 진입점 등록 없음(`pyproject.toml`에 `outbox_requeue` 없음).
- 백엔드 VERIFY 한 번(`.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·sync 없음, 합성 `tmp_path` 파일만): `ruff check .` All checks passed · `ruff format --check .` 848 files already formatted · `mypy` Success: no issues found in 118 source files ·
  `pytest -q` **2699 passed, 2 skipped, 13 deselected**, 8 warnings(191.92s), Required test coverage of 100% reached — TOTAL 8341문 0 누락·1870분기 0 부분, `src/setlister/tracking/outbox_requeue.py` 240문·58분기 100%. rc=0.
  - Windows 건너뜀 2건(예상된 것): `test_outbox_requeue_backup.py::test_backup_is_owner_only_on_posix`("POSIX permissions", E3), `test_outbox_requeue_open.py::test_aliased_outboxes_are_refused`의 심볼릭 링크 경우("symlinks unavailable", 하드 링크 경우 2개는 통과, 링크 분기 커버리지는 monkeypatch). 경고 8건은 기존 서드파티 폐기 경고·`test_chroma`이며 115와 무관.
  - 13 deselected는 기본 마커 선택으로 빠진 e2e이고, E2E·프론트엔드는 이 스펙이 건드리지 않아(백엔드 오프라인 CLI 모듈 하나, UI 없음) 총괄 지시대로 실행하지 않았다. 기존 보존 목록은 이 전체 실행에 포함되어 통과했다.
- 이름 대조(같은 실행의 `--junitxml`): tasks.md `테스트:` 줄의 이름 37개가 모두 실행 목록에 있고 실패 0, 115 테스트 다섯 파일 170건. 건너뜀은 위 두 건뿐. T3 추가 `test_partial_created_after_preflight_is_preserved`, T5 추가 `test_cli_usage_errors_touch_nothing`도 실행·통과.

| AC | 테스트(실행된 경우 수) | 결과 |
|---|---|---|
| AC-1 | `test_outbox_requeue_open.py`: `test_usage_errors_touch_nothing`(21)·`test_read_write_uri_escapes_the_path`·`test_unavailable_outboxes_are_not_created`·`test_aliased_outboxes_are_refused`(2 + 1 skip)·`test_open_keeps_the_file_and_its_journal_mode`(2)·`test_locked_outbox_open_is_bounded`·`test_module_imports_and_dependency_direction`; CLI 경로 `test_outbox_requeue_cli.py::test_cli_usage_errors_touch_nothing` | 통과(심볼릭 링크 1건 Windows skip) |
| AC-2 | `test_outbox_requeue_policy.py`: `test_allowed_rows_return_their_guard`(2)·`test_reason_identity_spool_matrix`(42)·`test_unknown_and_missing_rows_are_refused`(7)·`test_inconsistent_stored_values_are_refused`(6)·`test_unsupported_schemas_are_refused`(4)·`test_refusals_write_nothing` | 통과 |
| AC-3 | `test_outbox_requeue_backup.py`: `test_backup_includes_wal_commits_and_is_one_file`·`test_file_copy_counterexample_misses_wal`·`test_existing_names_are_never_overwritten`(8)·`test_backup_errors_keep_the_outbox`·`test_incomplete_backups_fail_verification`(6)·`test_link_failure_leaves_no_final_name`·`test_backup_name_carries_no_path`·`test_stale_sidecars_are_removed_by_sqlite_counterexample`(2)·`test_locked_source_fails_closed_in_bounded_time`·`test_stop_on_busy_statuses`·`test_backup_is_owner_only_on_posix`(skip) | 통과(POSIX 권한 1건 Windows skip) |
| AC-4 | `test_outbox_requeue_apply.py`: `test_requeue_matches_the_tracking_outbox_twin`(2)·`test_backup_keeps_the_stopped_row`·`test_changes_after_backup_are_stale`(6)·`test_other_rows_may_change`·`test_busy_writer_and_blocked_commit_change_nothing`(2)·`test_set_clause_matches_the_outbox_requeue`·`test_commit_outcome_and_close_in_finally` | 통과 |
| AC-5 | `test_outbox_requeue_cli.py`: `test_cli_requeues_and_reports_without_paths`·`test_second_run_is_refused_without_a_new_backup`·`test_refusals_map_to_exit_codes`(13)·`test_cli_ignores_the_tracking_environment`·`test_defaults_use_process_argv_stdout_and_clock`·`test_cli_module_imports_and_dependency_direction` | 통과 |

- 결정 대조(코드 `outbox_requeue.py` ↔ 위 테스트·T1~T5 검토 기록):
  D1 새 모듈 하나·`sqlite3`만(SQLAlchemy·`outbox_inspect`·`setlister.api` import 0건), 진입점 없음 · D2 세 인자 각 한 번·반복 거절·`--confirm` 없으면 64(`test_usage_errors_touch_nothing` 21) · D3 `is_symlink()` 거절·`resolve(strict=True)`·`st_nlink != 1` 거절·`mode=rw` 이스케이프 URI · D4 `user_version == 2`·`REQUIRED_COLUMNS` 확인 · D5 별도 `mode=ro` 연결 `src.backup(dst, progress=…)`(pages 기본 -1) → `journal_mode=DELETE` → `mode=ro` 재검증(`BEGIN`/`ROLLBACK`) ·
  D6 백업은 `BEGIN IMMEDIATE` 앞, 잠금 안은 재확인·`UPDATE`·`COMMIT` · D7 `permanent`·`attempts_exhausted`만(42 조합) · D8 `identity` `resolved`·`unresolved`만·스풀 행 거절 · D9 같은 폴더 `tracking-outbox-requeue-<key>-<now_ms>.sqlite3`·`.partial` → `hardlink_to` → 해제 · D10 조건부 `UPDATE`의 `WHERE`에 `state`·`stop_reason`·`identity`·`attempts`·`create_attempts`·`updated_ms` · D11 `EXIT_CODES` 표(13 거절 + 성공) · D12 `time.time_ns() // 1_000_000`, 주입 가능한 `clock_ms`, 환경 변수 읽기 0건.
  E1 `stop_on_busy`가 `SQLITE_BUSY`·`SQLITE_LOCKED`에서 던짐(`test_stop_on_busy_statuses`) · E2 열기 잠금 `outbox_unavailable`(`test_locked_outbox_open_is_bounded`) · E3 `partial.touch(mode=…, exist_ok=False)`, 권한 단언 POSIX만 · E4 신뢰 폴더 가정(코드 분기 없음, 문서 가정) · E5 미리 있는 이름·보조 파일 거절(`test_existing_names_are_never_overwritten` 8·`test_partial_created_after_preflight_is_preserved`) · E6 `in_transaction`이면 `ROLLBACK`, `close()`는 `finally`(`test_commit_outcome_and_close_in_finally`) · E7 import 24개(1~15행 실제 이름 = 도우미 상수, 테스트 통과) · E8 `StopReason(...)`·`RunIdentity(...)` 변환(188·189행). 모두 일치.
- CONTRIBUTING 3.1: 새 모듈에 `Any`·`# type: ignore`·`setlister.api` import 0건, 컬렉션은 매개 변수화(`dict[str, frozenset[str]]` 등), 새 Protocol·추상 클래스 없음, 새 pydantic 모델은 `RequeueArgs`·`RowGuard`·`TableCounts` 셋(결정 기록대로).
- 화면 확인: 해당 없음(UI 없음).
- 비차단 관찰: 1) T3 관찰 1~4·T4 관찰 1~5(상대 경로 `as_uri` `ValueError`는 호출자가 절대 경로만 넘김, 링크 뒤 `.partial` 해제 실패 시 검증된 최종 이름이 남는 미정 경우, 처리기 안 `ROLLBACK` 실패는 날 예외, 모든 `OperationalError` → `OUTBOX_BUSY`, 트리거 `ABORT` → `OUTBOX_UNAVAILABLE`)는 그대로이며 계약 보충 후보다. 2) POSIX 권한·심볼릭 링크 경우는 이 Windows에서 실행되지 않았으므로 POSIX에서 한 번 돌려 보면 좋다. 3) 이 검증에서 실제 outbox·DB·`data/`·`.env`·네트워크·포트·E2E·설치는 쓰지 않았다.
- 남은 것(115 밖): 운영 outbox 실행·`deploy/README.md` 안내는 G-Z6(FO-6), `specs/README.md` 현황과 099·114·106 표의 115 링크·K1~K8 반영은 총괄(FO-7), FO-1~FO-5 후속.

## 미결 사항

- 없음(설계 범위). 시작 조건 충족 — T1부터. 운영 outbox 실행은 G-Z6, FO-1~FO-7은 범위 밖 그대로.
