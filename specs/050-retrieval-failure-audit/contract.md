# 050 계약

## 순수 기하 진단

`setlister.pipeline.retrieval_diagnostics.diagnose_query(query: NDArray[float32], references: NDArray[float32], ids: Sequence[str], expected_id: str) -> RetrievalDiagnosis`

query는1차원,reference는2차원이고 모두유한·비영norm·같은차원이며각벡터에비어있지않은ID가있어야한다.
기존 raw_song_scores의 nsqeuc(제곱유클리드/차원수), 기존song_scores의 단위float32 cosine/max-pair를 재사용한다.
cosine 정규화는 기존spike_033.normalized와같은 float32 linalg.norm으로 한다.
예상곡은IDs에있어야한다. 입력배열/IDs를 수정하지 않는다. 타이브레이크는 기존곡ID순서다.

RetrievalDiagnosis: raw_ranking/cosine_ranking:list[tuple[str,float]], expected_raw_rank/expected_cosine_rank:int,
chunks:list[ReferenceGeometry]. 각chunk는 song_id/reference_index/query_norm/reference_norm/raw_distance/cosine/
radial_term/directional_term을 갖는다. raw_distance = radial_term + directional_term (부동소수점허용오차).
radial=(||q||-||r||)^2/d, directional=2||q||||r||(1-cos64)/d. cosine표시값은순위와같은float32이며 분해는float64다.
0norm과잘못된입력은ValueError다. 점수·norm은진단용이고새수락임계값/정답이아니다.

## scripts/diagnose_050.py

root E:/TrackSync/experiments/review-050. 047 test-results/reference/query NPZ/metadata/plan,045 refs target part,
049 diagnostic/confirmation계보 및048 protected baseline을 읽기전용검증한다.
기존5창의raw/cosine전체405곡ID순서와점수를각각atol1e-6/rtol1e-7로검증한다. 순위ID는정확히동일해야한다.
추가모델추론/오디오다운로드/새독립평가/기존수락재계산은하지않는다.
target2개reference가원래part와동일하고provider trackId/preview source URL·메타SHA/길이를검사한다.
출력 manifest.json/diagnostic.json/receipt.json은exclusive-create이며재실행은동일입력/산출물SHA확인후재사용한다.
manifest는원본파일/049결과/분석코드와사용한src/기존점수함수SHA를묶는다.
diagnostic에는순위재현오차/유한값/norm/정답각창/상위오답/거리항/preview길이·전체metadata길이/
preview원곡위치unknown/오디오내용미청취/가설별증거한계를포함한다.

## 기록과 후속계획

별도 MLflow run은 development_failure_diagnostic이며 source_test_consumed=true, service_approved=false,
inference_executed=false, primary_result_unchanged=true로표시한다. 저장벡터재계산을새추론이나새정답평가로세지않는다.
기존047/049 run/Dataset/Issue/046준비Dataset은수정하지않는다. 진단아티팩트와recorded_output Trace를연결한다.
F에는이진단의파일·새run아티팩트·최신SQLite online backup·Gitbundle만추가보존하고
기존전체MLflowartifact/모델bytes는검증된049/047백업을참조한다.
서비스계획은성공기준을자동승인하지않는다. 사용자가 `채움 확대: 자동 채움 정밀도 95% 목표`를 선택했고
root/service-target-decision.json에 원문/시각을 별도로 보존한다. 95%는 현재 성능이 아닌 후속 검증 목표다.
영상단위분리/전체SEG오류·곡명·음악없음·판단불가/모델점수미열람정답/
모델선정과보정과test역할분리/정체검색제안자동정답금지를유지한다. 독립평가의 표본/신뢰수준/채움률 기준은 후속에서 명시하고
미확인항목은pass로표시하지않는다. 모델/새참조/임계값 변경은 이 목표 선택만으로 승인하지 않는다.
앱API/DB/UI 변경없음.
