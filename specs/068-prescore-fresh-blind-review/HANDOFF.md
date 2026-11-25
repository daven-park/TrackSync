# 068 인계 — 실제 사람 청취에서 멈춤

활성 root E:/TrackSync/experiments/review-068-recovered, UI http://localhost:8774/ .
Orca server terminal term_c260ef40-46df-4470-90fd-94b90a4ea25c, browser bdb08868-2d66-4a8b-abd8-6c3d9dd6dff0.
기존8773봉인은 이전063이므로 다시 검수하지 않는다. 새8개만20초씩 듣고 저장·봉인한다.
목록에서 못 찾으면 제목/가수를 원문 입력할 수 있고 Music 새창 검색은 수동 확인용이다.
모르면 미확정으로 둔다. 모델 결과에 맞춰 사람 정답을 수정하지 않는다.

현재 new inference0/recognition_scored=false/labels0이며 pending Dataset 기대값0이다.
실제 gold를 추측해서 채우거나 사용자 대신 봉인하지 않는다. 사용자가 봉인했다고 하면 root의 SHA/청취·예측비노출 선언을 검증한다.
별도069 SDD에서408/816·모델·θ를 동결한 상태로 새8query를 bounded GTX1080 float32/seed33/batch1으로 추론하고 평가한다.
정답을 보고 참조/임계값/표본을 바꾸지 않는다. test 원문과 provider ID 파생 mapping을 따로 보존한다.
후속069의depends_on은068 Done이며 사람 봉인이 실제 선행 조건이다.

표본은 source별4/19,4/33이며 모든 방송 대표 표본이 아니다. 작은8개와 실제 가창자 독립성 미확인 상태로95%를 승인하지 않는다.
precision 분모는 실제 accepted만, known fill/rank와 non-singing/outside 오채움/미확정/실패도 별도로 기록한다.
현재 MLflow pending Dataset은 그대로 두고 봉인 gold는 새 Dataset/계보로 남긴다. 원래063 pending·064 gold 등 부모 불변.
E/F parent067 chain/새metadata조건/원래 실패068/SQLite/bundle을 SHA검증해 복원한다.
