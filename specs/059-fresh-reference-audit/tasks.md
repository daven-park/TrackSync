# 059 태스크

기존순수 rank/threshold/reference_windows/metadata qualification을 재사용한다.
새 도메인/서비스 API는 없다. 새 scripts의 합성 파일I/O 검증과 실제 metadata/GPU/native 경계를 구분한다.
평가 코드도 추론 전 잠금에 들어가야 하므로 순수 평가 구현(T3)을 실제 추론(T4)보다 먼저 수행한다.
각 태스크 ruff→format check→mypy→pytest-q100%, 마지막 고정7단계를 수행한다.

### T1 원래 네 곡의 참조 계보를 감사한다
- AC: AC-1
- 테스트: 합성/실자료 I/O — .agent-reports/059-audit-control.py / 원본ID·2행·preview-local구간·벡터/결과 SHA·입력 변조 거절·재사용
- 수정 파일: scripts/audit_059.py
- 커밋: `feat(audit): trace the four fresh-pilot reference sources`
- [x] RED — audit_059 없음 ModuleNotFoundError
- [x] GREEN — 4곡8행 원래parts와 동일·preview구간·유한norm/계보·불일치/변조 거절·재사용
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 metadata로 확인한 Music 참조 조건을 동결한다
- AC: AC-2
- 테스트: 합성/실제 metadata I/O — .agent-reports/059-prepare-control.py / 신원·앨범·버전·길이/다중 후보 결정성·held·두구간·재사용/변조 거절
- 수정 파일: scripts/discover_059.py, scripts/prepare_059.py
- 커밋: `feat(experiment): freeze metadata-qualified fresh Music references`
- [x] RED — prepare_059 없음 ModuleNotFoundError
- [x] GREEN — 공식Music4곡 metadata/정확 반복표시/버전거절·후보동률/held·두구간·279입력 재사용/변조 거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 소비된 query의 고정 정책 개선과 회귀를 비교한다
- AC: AC-4
- 테스트: 합성 I/O — .agent-reports/059-comparison-control.py / 고정정책 오답/무수락·방송별·개발역할·참조행 교체/불변. 실제 baseline/출력 검증은T4
- 수정 파일: scripts/evaluate_059.py
- 커밋: `feat(validation): compare the fresh references under the fixed rule`
- [x] RED — evaluate_059 없음 ModuleNotFoundError
- [x] GREEN — 고정 정책 오답known/outside·무수락/빈분모·방송별·개발역할·행불변 합성검증
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T4a 전송 실패 시 원래 시도와 완료 부분을 별도 조건으로 보존한다
- AC: AC-2, AC-3, AC-4
- 테스트: 합성/실자료 I/O — .agent-reports/059-recovery-control.py / source·model·parts 일치/불일치거절·원래 파일 불변·6벡터재사용·held1·새추론0·재사용
- 수정 파일: scripts/resume_059.py
- 유형: 확인 테스트 — 기존 prepare/extractor lock에 실패 복구 계보 연결
- 커밋: `feat(experiment): preserve a recovered partial reference condition`
- [x] RED — resume_059 없음 ModuleNotFoundError
- [x] GREEN — 모델불일치거절·원래시도불변·3곡6벡터 명시적재사용·Music불가control held·복구추론0/재사용
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T4 고정 Music 구간만 GTX1080으로 추론한다
- AC: AC-3, AC-4
- 테스트: 실제GPU I/O — .agent-reports/059-extraction-check.py / 최대8참조·길이/float32/SHA·cleanup·재개0·구간 고정·실제 baseline 재현/고정 비교/재사용·변조 거절
- 수정 파일: scripts/run_059.py
- 유형: 확인 테스트 — 기존 embed_056.run/adapter 재사용
- 커밋: `feat(experiment): extract the locked fresh-reference windows`
- [x] RED — N/A 기존 extractor 확인; control 전송실패는T4a로 분리
- [x] GREEN — GTX1080 3곡6벡터·control held·19.993초/cleanup·재개추론0·baseline오차0·804행불변·고정비교/재사용·변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T5 개발 비교의 추적과 복원 근거를 남긴다
- AC: AC-5
- 테스트: native/실자료 I/O — .agent-reports/059-publication-check.py / 부모불변·새Dataset0·Trace/Issue·재게시0/F SHA·SQLite/bundle
- 수정 파일: scripts/log_059.py, specs/059-fresh-reference-audit/REPORT.md, HANDOFF.md
- 파일수 예외: native publisher와 최종 결과/재개 경계 문서 두개
- 유형: 확인 테스트 — 기존 native API 연동
- 커밋: `feat(tracking): preserve the fresh-reference development comparison`
- [x] RED — N/A 기존 native 연동 확인
- [x] GREEN — 새run·참조Trace3/실패1/비교1·Issue·새Dataset0·부모10/7/6·1077/199불변·재게시0·F1301SHA/SQLiteok33runs
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2, T4a |
| AC-3 | T4a, T4 |
| AC-4 | T3, T4a, T4 |
| AC-5 | T5 |
