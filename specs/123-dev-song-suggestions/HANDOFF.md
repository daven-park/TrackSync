# 123 HANDOFF — Dev 곡명 추천 (아침 승인 항목)

로컬 작업(T1~T10)은 끝났다. 남은 T11·T12는 클라우드 비용·서버 변경이 있어 **사용자 승인 뒤** Claude가 한다.

## 목표

Dev(`tracksync-test`, e2-custom 4 vCPU·8 GiB)에서 실제 YouTube 분석 1건의 노래 후보마다 CLEWS Top 3 추천과 점수가 보이고, 확정되고,
MLflow Run에 `recognition.mode=suggest`가 남는 것. 롤백(번들 디렉터리 이름 변경 → 재릴리스)으로 OFF가 되는 것.

## 정할 것

1. **GCS 버킷 생성·업로드 승인**: 비공개 버킷 1개(서울, 균일 접근, 공개 차단)에 2.3 GB(번들 8개 파일). 저장 비용은 월 수십 원 수준이지만 외부 자원 생성이다.
2. **GCS → VM 반입 방식**: VM에 서비스 계정이 없다(`deploy/gcp/main.tf`).
   - (a) 운영자 PC에서 서명 URL(1시간)을 만들어 VM에서 `curl`로 받기 — 인프라 변경 없음. 서명에는 키 없는 계정 가장 권한(`iam.serviceAccountTokenCreator`)이 필요할 수 있다.
   - (b) VM에 읽기 전용 서비스 계정 연결 — Terraform 변경·VM 중지가 필요하다.
   - 권장 (a). 막히면 IAP `scp`로 대체할 수 있다.
3. **Dev 릴리스 경로**: `release.yml`은 `main`의 CI 성공 커밋만 배포한다. 120 때처럼 후보 SHA를 Dev에 수동 배포할지, develop→main 병합 뒤 릴리스할지 정한다.

## 멈출 지점

- 실측 기준(contract 9절) 중 하나라도 넘으면 켜지 않고 보고한다: 로드 ≤ 120초, 창당 중앙값 ≤ 10초·최대 < 20초, backend 최대 메모리 ≤ 6.5 GiB.
- 이미지 빌드에서 `import nnAudio, einops, omegaconf`가 실패하면 멈춘다(로컬 Docker 데몬이 꺼져 있어 빌드를 확인하지 못했다).

## 참고

- 로컬 번들 `E:/TrackSync/runtime/recognition/bundles/clews-069`는 `code/**/__pycache__` 3개 때문에 `verify_bundle`이 실패한다. 업로드는 8개 파일만 스테이징한다(원본은 그대로 둔다).
- 이 PC 실측: 로드 2~6초, 첫 창 9.5초, 이후 창 약 1초. 실제 일치 클립 0.92, 나머지 0.43~0.49 — 0.58 "확신 낮음" 기준과 맞는다.
- 프런트 Playwright `stream-monitor.spec.ts`는 develop에서도 실패하는 기존 문제다(123과 무관).
- Codex 주간 사용량이 20% 아래로 남았다는 경고가 있었다(2026-12-26 새벽).
