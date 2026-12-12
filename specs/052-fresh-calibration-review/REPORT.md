# 052 결과

목표는 자동 채움 정밀도 95%를 향한 **보정 자료 준비**다. 현재 정확도 95%를 달성했다는 뜻이 아니다.
051은 기존 사후 1/1을 독립 평가로 인정하지 않았으며, 이 결론을 유지한다.

새 방송 3개에서 20초 창 12개(총 240초)를 동결했다. 각 방송에서 공개 곡목의 정확한 제목 단서 2개와
균일 추출 2개를 골랐다. 단서는 정답이 아니고 균일 추출은 음성 종류나 음성의 부재를 뜻하지 않는다.
선정에는 모델 점수·오디오·기존 사람 판정을 읽지 않았다. 원문 metadata 전체와 제외 목록/seed52/선정 코드 SHA를 보존했다.
동일 채널 자료이며 전부 calibration이다. 서비스 모집단을 대표하거나 독립 test로 쓸 수 없다.

| 항목 | 결과 |
|---|---:|
| 새 방송 | 3 |
| 청취 창 / 창 길이 | 12 / 20초 |
| 청취 음성 합계 | 240초 |
| 제목 단서 / 균일 추출 | 6 / 6 |
| 실제 저장 판정 / 새 추론 / 새 성능 평가 | 0 / 0 / 0 |
| 동결 catalog / 참조 변경 | 405곡 / 0 |
| MLflow Dataset 정답 입력 | 0/12 |
| MLflow 준비 Trace | 12 |
| 재게시 시 추가 실행 | 0 |
| 그대로 보존한 부모 run / Dataset / Issue | 4 / 3 / 2 |
| 기존 보호 파일 | 199개 불변 |

packet SHA: `deea05e8310f4ff4ab663c3b86d1f1b2759545d74eff15d074097c7f2351fe6c`.
E: `E:/TrackSync/experiments/review-052`.
F: `F:/TrackSync/experiment-backups/20261124-120500-052`, 121개 파일 SHA 검증, SQLite integrity `ok`, 27개 run.
전체 과거 artifact는 049→050→052 증분 계보, 모델 원본은 047 백업으로 복원한다. 소스 bundle과 최종 로그는 별도 final-evidence로 보존한다.

[MLflow 준비 실행](http://127.0.0.1:5050/#/experiments/1/runs/a8094158f9d04845b89ffc35645de625)
Dataset `d-7f0f11a7e7c145d2a2088ad5195cc510`은 기대 정답이 없는 준비 자료다. Trace 소요시간은 추론 속도가 아니다.
사용자 판정 이후에도 이 준비 Dataset을 덮어쓰지 않고 후속 봉인 결과를 별도로 연결한다.

실제 UI는 [localhost:8770](http://localhost:8770/)이다. 세 영상의 iframe 준비 상태, 375px 양 테마,
가로 넘침 없음, 콘솔 오류 없음, private404/외부Host403을 확인했다. 저장 시험은 별도 synthetic root에서
`synthetic_ui052`의 미확정 판정 1개만 썼다. 그 자료를 실제 정답에 합치지 않았고 QA 서버/탭은 종료했다.

Windows cp949가 MLflow 종료 URL의 이모지를 출력하지 못했다. 업로드 완료 후 RUNNING으로 남은
동일 실행의 artifact SHA/12행/빈 정답/12Trace/부모 불변을 검증하고 UTF-8 환경에서 FINISHED로 종료했다.
중복 실행은 만들지 않았다. 첫 uv 환경에는 MLflow가 없었으므로 기존 `.venv-gpu`를 사용했다. 실패 로그와 복구 근거도 보존했다.
UI 최초 RED 실행은 늦은 모듈 로딩과 편집이 겹쳐 증거에서 제외했다. 기준 HTML에서 3 passed/1 failed를
완전히 확인한 뒤 최종 HTML에서 4 passed를 확인했다.

태스크 검증은 `886 passed, 7 deselected`, `3083 Stmts / 0 Miss / 612 Branch / 0 BrPart / 100%`였다.
최종 고정 7단계 원문 표와 AC 대조는 spec.md 및 `.agent-reports/052.md`에 기록한다.

범위 밖 발견: 동결 catalog의 영문 표기와 동결 제공자 metadata의 한글 표기가 달라 기존 검색이
일부 곡을 놓칠 수 있다. 특정 클립의 정답으로 유도하지 않도록 모든 catalog의 제공자 별칭을 동일하게
연결하는 별도 후속 스펙이 적합하다. catalog ID/제목·참조·판정은 바꾸지 않는다.

사람 판정 전 임베딩/threshold/새 평가를 실행하지 않았다. 이후 흐름은 USER_ACTIONS.md와 HANDOFF.md를 따른다.
