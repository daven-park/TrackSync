# 062 계약

root E:/TrackSync/experiments/review-062, metadata E:/TrackSync/experiments/discovery-062.
061 validation-condition.json과 references.npz/model-plan/provider-plan/catalog packet을 검증·동결한다.
규칙은 scores와 새 정답을 보기 전에 protocol.json으로 고정한다. 파일은 write-once/SHA와 재사용 검증을 따른다.

## source frame
8 host 순서: 징버거, 릴파, 주르르, 비챤, 아야츠노유니, 아이리칸나, 아카네리제, 네네코마시로.
각 host의 검색은 '<host> 노래방 다시보기 타임라인', '<host> 노래뱅 풀버전 타임라인' 순서다.
쿼리당 상위8개를 순서대로 metadata 확인하며 첫 적격1개만 선택한다.
host가 제목/채널명에 명시되고 1200초 이상, 제외/중복 video·channel 및 모음/모아보기/합동/킬링보이스는 거절한다.
native chapters 우선, 없으면 설명/상위댓글에서 유효 timestamp가 가장 많은 맨 첫 timeline을 사용한다.
곡명/가수명/catalog일치로 거르지 않는다. 중복 시작시간 제거·시간순 정렬 후 길이20초 이상 구간 중
구간 중앙20초를 창으로 삼아 Random('62:frame:'+video_id)으로 최대16개를 무복원 추출한다.
metadata/검색/실패·선정·비선정 사유를 모두 기록한다. 2host 이상·총16창 이상이 아니면 추가 점수 없이 자료부족을 보고한다.
프레임은 공개 타임라인이 있는 이 검색결과 subset이다. 운영 전체/전방송 대표성·실제 가창자 독립성은 주장하지 않는다.

## inference
scripts/embed_062.py: run(root, limit<=32, max_seconds<=480). 061 조건 고정, 새 query만 생성한다.
실패도 terminal 시도로 기록하며 다른 창/영상/모델/threshold로 대체하지 않는다. 누락은 수락 결과가 없는 실패로 별도 집계한다.
원시 float32(1,1024)/norm·per-song maximum L2 cosine 전체405순위·정책 수락을 private에 저장한다.
시작·코드/모델/참조SHA·다운로드/추론시간·성공/실패·재사용을 남긴다. 모델 load/Trace overhead와 inference latency를 구분한다.
모든 frame 시도 끝나기 전 표본을 만들지 않는다. 임시 오디오는 TemporaryDirectory 안에서만 만들고 삭제한다.

## accepted sample and human review
N은 프레임 중 실제 수락된 출력 개수다. 모집단은 이 유한한 N개이며 failed/nonaccepted는 이 정밀도 분모가 아니다.
N=0이면 검수0/정밀도 정의불가이며 자료부족 기록만 만든다. accepted/frame은 수락률이며 정답채움률이 아니다.
K=floor(0.95*N), n은 C(K,n)/C(N,n)<=0.05 인 최소값이다. n>K이면 분자는0.
이는 정확 hypergeometric 무오류 검증 계획이다. 고정 N 수락프레임에만 해당하며 전체서비스 게이트를 완화하지 않는다.
근거: https://ucb-stat-159-s21.github.io/site/Notes/binom.html#hypergeometric-confidence-bounds
Random('62:accepted-sample')으로 정렬된 N개에서 n개를 한 번 무복원 추출하고 전 순서를 고정한다.
첫 묶음 min(8,n)만 review/batch-01에 제공한다. 다음 묶음은 봉인한 현재 묶음이 전부 정답일 때만 같은 표본 다음 순서로 제공한다.
오답/미확정 하나면 이 all-correct 계획의 성공은 불가능하므로 인증 시도를 중단한다. 실패를 지우거나 재표집하지 않는다.
봉인 전 correctness/모델답 피드백을 노출하지 않는다. 전체 n 성공 전 95% 인증 금지. 실패 prefix를 전체 정밀도 추정치로 보고하지 않는다.

기존 BlindStore/blind_044.html을 재사용한다. /api/packet은 일반 '새 방송 청취 N' 제목/영상/20초/동결 catalog만 노출한다.
metadata song hint/모델 점수/예측/표본 나머지 identity는 브라우저 API에 노출하지 않는다.
동일 ID 승인에 따른 동결 provider alias 검색은 별도 sidecar로 연결한다. 새 검색 결과로 정답을 대신 확정하지 않는다.
미청취/예측노출/불완전검수는 기존 입력검증에 따라 봉인 거절한다. 사람만 실제 청취 후 봉인한다.

## tracking
새 run은 label_status=unreviewed, service_approved=false, independent_evaluation=false.
첫 review batch의 검수 전 Dataset expectations는 비워 두며 human truth로 해석하지 않는다.
query recorded Trace와 표본계획 Trace·Issue에 조건/실패/모집단 scope를 남긴다. private 예측 artifact는 UI와 분리한다.
기존13run/7Dataset/9Issue·원본/보호199SHA 불변·재게시 추가run/Dataset0을 확인한다.
F online SQLite backup/integrity와 artifact SHA·모델/061복원계보·최종git bundle을 검증한다.
