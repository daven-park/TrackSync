# 067 실제 결과

066 실패 원본을 보존하고 Dried Flower의 다른 공식 Music ATV b7ewo5CIkM8을 같은 Apple ID1534620183의
원본 single/artist/title/album/duration로 자격화했다. metadata 확인과 실제 접근 확인을 구분했으며 두 창 추출에 성공했다.

| 항목 | 기존405 조건 | 복구408 조건 |
|---|---:|---:|
| 카탈로그 곡 / 참조 행 | 405 / 810 | 408 / 816 |
| 검수한 노래3건 중 카탈로그 포함 | 0/3 | 3/3 |
| 고정 θ에서 맞게 자동 채움 | 0건 | 1/3 (33.3%) |
| 비가창 잘못 자동 채움 | 0/5 | 0/5 |
| 자동 채움 정밀도 | 정의 불가(0건) | 1/1 (개발 자료) |
| 서비스 정밀도95% 게이트 | 미통과 | 미통과 |

| 사람 검수 곡 | 확장408 정답 순위 | 정답 점수 | 자동 채움 |
|---|---:|---:|---|
| Dried Flower / Yuuri | 17 | 0.336476 | 거절 |
| 오랜 날 오랜 밤 / AKMU | 337 | 0.035474 | 거절 |
| 폰서트 / 10CM | 1 | 0.654267 | 정확한 채움 |

θ=0.5815728306770325 유지. 노래3건 Top1/Top5=1/3, MRR=0.3539302962.
원문 outside3·strict identity는 수정하지 않았다. 같은 제공자 ID의 파생 membership으로 확장 catalog 포함 여부만 별도 기록했다.
기존810행 raw/norm/ids와8query는 그대로이며 baseline405 전체 순위·판정을 재현했다(고정 수치 허용오차1e-6 + 순서/판정 동일).

이번 새 참조 inference2 / 기존066 참조 재사용4 / baseline대비 추가 참조6 / query inference0 / 학습0 / 임계값 보정0이다.
재사용 NPZ는 byte동일이고 원래 metadata/실행lock/source-plan SHA를 보존했다. 임시 audio0이다.
3곡을 넣었다는 사실이3곡을 인식했다는 뜻은 아니다. 두 낮은 점수가 원본 참조 구간·입력 구성·가창 차이 중 무엇 때문인지는
이 실험만으로 단정하지 않는다. 사람 라벨을 모델 결과에 맞춰 고치지 않았다.

대상은 이미 거절점수로 골랐고 검수 결과를 보고 보강한8건이다. 독립 정밀도/운영 전체 성능/95%달성 근거가 아니다.
MLflow run a3e9fd9254c248d397d4be63d5e50cf1: 참조Trace3 + 비교Trace8 + 요약Trace1/Issue. Dataset0.
원래 gold Dataset과 pending Dataset, 부모 run/Dataset/Issue는 그대로 유지한다.

검증 원문/coverage 전체표/태스크 해시/AC 대조/backup SHA/git bundle은 `.agent-reports/067.md`와 close receipt에 기록한다.
