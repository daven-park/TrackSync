# 049 사용자 확인 뒤의 별도 사후 진단

사용자가 “맞아 두개는 해당 노래들이야”라고 명시적으로 답했다.
There's Noting Holdin' Me Back은 There's Nothing Holdin' Me Back / Shawn Mendes,
senorita는 Señorita / Shawn Mendes & Camila Cabello로 별도 정체 확인을 기록했다.
질문 맥락·원문 답변·기록 시각·제안/최초결과SHA는 append-only confirmation 파일에 보존했다.

이 확인은 최초 결과를 본 뒤 이뤄졌다. 다음 수치는 같은5개 창의 저장 순위/수락에 적용한 **사후 해석 진단**이다.
새 독립 평가나 모델 성능 향상이 아니며, 새 추론/학습/임계값 적용/primary 재채점은0회다.

| 집계 | 공식 raw 순위/기존 raw 거절정책 | 기존 cosine 순위/수락정책 |
|---|---:|---:|
| 확인된 catalog 곡 수 | 3 (원래1 + 사후확인2) | 3 (동일) |
| 1위 검색 | 2/3 (66.7%) | 2/3 (66.7%) |
| 상위5 포함 | 2/3 (66.7%) | 3/3 (100%, 표본3개) |
| MRR | 0.6923 | 0.7333 |
| 전체 창 중 수락 | 0/5 | 1/5 |
| 수락 중 확인 곡과 일치 | 측정불가 (수락0) | 1/1 |
| 확인곡의 올바른 자동 채움 | 0/3 | 1/3 |
| 여전히 목록밖 선언인 창의 수락 | 0/2 | 0/2 |

| 곡 | 정체 근거 | raw 순위 | cosine 순위 | 기존 cosine 수락 |
|---|---|---:|---:|---|
| There's Nothing Holdin' Me Back | 이번 사용자 의미 확인 | 1 | 1 | 수락·일치 |
| yours / 데이먼스 이어 | 원래 봉인된 catalog ID | 13 | 5 | 거절 |
| Señorita | 이번 사용자 의미 확인 | 1 | 1 | 거절 |

따라서 기존 cosine 수락1건은 확인된 곡과 일치한다. 원래 엄격 문자열 집계에서 목록밖 선언 수락으로
분류된 이유는 해당 입력의 철자 차이였다. 이를 확인하지 않은 채 실제 음악 오수락으로 단정해서는 안 됐다.
원래 결과는 입력/규칙이 고정된 당시의 집계로 보존하며, 이 추가 해석으로 대체하지 않는다.

## 최초 결과와 달라진 것은 라벨의 정체 해석뿐

- 최초: 엄격 매핑 known1/목록밖선언4, cosine 수락1건은 그 선언 기준의 unknown 수락이었다.
- 사후: 원래known1 + 의미확인2 = known3/여전히목록밖선언2. 같은 수락1건이 확인된 곡과 일치한다.
- raw/cosine 전체405곡 순서와 원래 수락 플래그/곡ID는 그대로다. 모델/전처리/카탈로그/규칙도 바뀌지 않았다.
- 데이터와 점수를 새 정답에 맞춰 생성하지 않았다. 합성 제어에서는 저장 순서·수락을 고정한 채 숫자 점수만 바꿔도
  사후 요약이 완전히 같았다. 실제 정체 확인은 모델 점수가 아닌 이번 사람 답변에 연결했다.

## 서비스 승인이 계속 보류인 이유

1. 일치 수락1/1은 한 사례이며 자연스러운 운영 정밀도를 추정하지 못한다. 확인곡 자동 채움은1/3이다.
2. yours는 여전히 raw13위/cosine5위로 1위가 아니다. 입력 오타와 독립적인 검색 실패가 남아 있다.
3. raw는 기존 보정용6개에서 거리 겹침이 있어 전부거절하는 정책이다. cosine과 운영점이 비대칭이라 수락 결과로 거리 우열을 단정하지 않는다.
4. 같은 방송/퍼포머의5개20초 창이며 공개 곡목으로 양성 후보를 선별한 표본이다. 전체방송·장르·운영 분포를 대표하지 않는다.
5. 보정용은 이미 본6개이고 이test도 이미 소비됐다. 전체SEG의 미검출/BGM/가창 경계 성능은 측정하지 않았다.
6. 의미확인은 결과 공개 뒤이므로 독립test 정답을 소급 확정한 것으로 표현하지 않는다.

## 기록과 보존

- root: E:/TrackSync/experiments/review-049, 확인증거는 review-047-identity-audit/confirmation-20261124T005357693444Z.json.
- 원래046/047 파일199개/ReviewDocument/봉인/lock/최초결과·receipt/proposal의 과거pending 상태를 유지했다.
- 원래047 MLflow run/Issue/Dataset 및046 준비Dataset은 게시전후 내용이 동일하다.
- 최종 MLflow run: [049 사후 진단](http://127.0.0.1:5050/#/experiments/1/runs/cdc03fd7a52b46569adbcbae9e14da5a).
  Dataset d-72eb01a429b94e7bb2084494b995c153, recorded_output 창Trace5개+readiness1개,
  Issue iss-1f73e771ad414d769cd27cc3a3baf7d9. 새Dataset은 post-test/non-independent임을 명시했다.
- 처음 게시된 서식검사 전 시도도 삭제하지 않았다. publication-attempt-1에 소스/receipt/manifest를 보존하고
  eb653068154d42f5ad46d4db097f766f run을 superseded로 연결했다. 중복 Issue는 그 이유와 최종Issue 링크를 남겨 제외했다.
  두 게시 모두 같은1회 사후 계산의 기록이며 모델 추론/독립 평가를 추가하지 않았다.
- F:/TrackSync/experiment-backups/20261124-100900-049에 결과/확인증거/MLflow SQLite 온라인 스냅샷/전체artifact를 SHA 대조 보존한다.
  최종Git bundle·검증 로그·한국어 보고서는 같은 백업의 final-evidence에 추가한다.

검증 수치/전체 파일별 커버리지 원문과 태스크/AC 표는 `.agent-reports/049.md`, 다음 경계는 [HANDOFF.md](HANDOFF.md).
