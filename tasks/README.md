# 구현 태스크

무엇을 어떤 순서로 나눠서 만드는가. 설계 근거는 [DESIGN.md](../DESIGN.md), 개발 방식은
[CONTRIBUTING.md](../CONTRIBUTING.md) 5장과 [test-pipeline 스킬](../.claude/skills/test-pipeline/SKILL.md).

## 진행 현황

| 파일 | 마일스톤 | 완료 / 전체 | 상태 |
|---|---|---|---|
| [00-foundation.md](00-foundation.md) | 선행 완료 (Phase 0, 카탈로그 API, OAuth, 테스트 인프라) | 64 / 64 | 완료 |
| [01-ingestion.md](01-ingestion.md) | M1 수집 | 66 / 80 | **진행 중** — 다음: ING-10.1 |
| [02-ui.md](02-ui.md) | M2 UI (수동 트랙리스트 + 댓글 복사) | 0 / 46 | 대기 |
| [03-segmentation.md](03-segmentation.md) | M3 구간 분류 | 0 / 6 + SEG-4 | 대기 (SEG-4는 SEG-0 후 분해) |
| [04-recognition.md](04-recognition.md) | M4 곡 인식 | 개요만 | M3 완료 시 분해 |

마이크로 태스크를 끝낼 때마다 해당 파일의 체크박스와 이 표의 숫자를 같이 갱신한다.

## 태스크 크기 규칙

- **마이크로 태스크 1개 = 한 문장으로 쓰는 동작 1개 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 1개.**
  한 문장에 "그리고"가 들어가면 둘로 쪼갠다.
- 구현 중에 선행 작업이 필요하다고 발견하면(예: 옛 Task 9에서 청크 시작/끝 시각이 DB에 없던 것)
  **그 자리에서 멈추고**, 새 마이크로 태스크를 현재 태스크 앞에 추가한 뒤 그것부터 끝내고(커밋)
  돌아온다. 현재 태스크의 범위를 몰래 키우지 않는다.
- 다음 마일스톤만 마이크로 태스크까지 분해한다. 그 뒤 마일스톤은 개요만 두고, 차례가 왔을 때 분해한다.
- 태스크 문서와 실제 구현이 어긋나면(티어, 파일, 동작) 구현을 맞추거나 **문서를 먼저 고친다**.
  어긋난 채로 진행하지 않는다.

## 이 문서 사용법

1. 진행 현황의 "다음" 태스크를 고른다 (파일 안에서 위에서부터 순서대로).
2. CONTRIBUTING.md 5.1 절차대로 RED → GREEN → VERIFY.
3. VERIFY 보고는 CONTRIBUTING.md 5.5 형식 (`N passed` + 커버리지 표 원문).
4. 태스크의 "커밋" 줄 그대로 커밋하고 체크박스 4개를 모두 채운다.

## 템플릿

```
### ING-10.2 모든 청크가 done이면 Source를 done으로 마무리한다
- 테스트: unit — tests/test_youtube_pipeline.py::test_process_youtube_job_marks_done_when_all_chunks_succeed
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): mark Source done when every chunk succeeds
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
```

완료된 태스크는 압축 표 `| ID | 동작 | 테스트 |`로 기록한다. 재구성(2026-10-02) 이전 작업은
테스트 함수 1개를 1행으로 회고 기록했고, 커밋은 그룹 단위 일괄이었다.

## ID 체계

- `F-n` 선행 기반, `ING-n` 수집, `UI-n` 화면, `SEG-n` 구간 분류, `REC-n` 곡 인식.
- `ING-6`은 그룹(기능 단위), `ING-6.2`가 실제 작업 단위(마이크로 태스크).

### 옛 tasks.md 번호 매핑

| 옛 번호 | 새 ID |
|---|---|
| Task 1 Source/Chunk 모델 | ING-1 |
| Task 2 ffmpeg 추출 + 청크 분할 | ING-2 |
| Task 3 사전 용량 체크 | ING-3 |
| Task 4 `POST /jobs/youtube` | ING-4 |
| Task 5 `POST /jobs/video` | ING-5 |
| Task 6 청크 상태 추적 + 재개 | ING-6 |
| Task 7 청크 병렬 처리 | ING-7 |
| Task 8 재시도 정책 | ING-8 |
| Task 9 상태 폴링 + 타임라인 API | ING-9 |
| Task 10 임시 파일 정리 | ING-12 |
| Task 11 프론트 업로드 화면 | UI-2 |
| Task 12 프론트 폴링 + 타임라인 | UI-4, UI-5 |
