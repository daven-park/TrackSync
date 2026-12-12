# 070 태스크

### T1 069의 고정 입력을 실행용 번들로 게시한다
AC: AC-1
테스트: unit — tests/test_recognition_bundle.py::test_bundle_publish_reuse_and_tamper, test_bundle_rejects_invalid_source
수정 파일: scripts/recognition_bundle.py
커밋: `feat(recognition): publish the fixed runtime bundle`
- [x] RED — missing recognition_bundle module
- [x] GREEN — 2 passed, real bundle published and reused
- [x] VERIFY — ruff, format, mypy, 988 passed, 100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
