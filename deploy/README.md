# TrackSync 배포 안내

[GCP 릴리스와 메일 설정](#gcp-릴리스와-메일-설정), [Dev MLflow 실시간 기록](#dev-mlflow-실시간-기록-개발-서버-전용)은 아래에 정리했다. 첫 절은 별도 시연 환경에만 적용한다.

## 비공개 Linux 시연

단일 x86-64 Linux 호스트에서 Compose로 백엔드 1개, Next.js 1개, Caddy 1개를 실행한다. Caddy만 호스트에 HTTPS를 게시한다. 기본 접속 경로는 SSH 터널이다. 브라우저는 같은 출처의 `/api`를 사용한다. 분석에는 CPU PANNs를 사용하고, 곡명은 시연자가 결과 화면에서 직접 확인하고 확정한다. Dev에서는 CLEWS 곡명 추천을 켤 수 있다([Dev 곡명 추천](#dev-곡명-추천-개발-서버-전용)).

## 호스트와 마운트

1. Docker Engine, Compose v2.17 이상, BuildKit, `curl`, `openssl`과 `sqlite3`가 설치된 Linux 호스트에서 실행한다. 빌드에는 컨테이너 레지스트리, Debian, PyPI, PyTorch CPU 인덱스, npm 및 Next.js 폰트 소스에 대한 아웃바운드 연결이 필요하다.
2. 전용 파일시스템을 먼저 마운트한다. EC2에서는 이미 연결한 EBS를 사용할 수 있다. 재부팅 후에도 같은 위치에 올라오도록 UUID로 마운트를 설정한다. [Amazon EBS Linux 마운트 가이드](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html)
3. 저장소 루트에서 다음을 실행한다. 마운트에 `app`과 `tls`가 없으면 Compose가 시작에 실패한다. EBS가 임시로 빠졌을 때 루트 디스크에 같은 하위 디렉터리를 만들면 안 된다.

```bash
export TRACKSYNC_STATE_DIR=/srv/tracksync-state
mountpoint -q "$TRACKSYNC_STATE_DIR" || exit 1
sudo install -d -m 0750 -o 10001 -g 10001 "$TRACKSYNC_STATE_DIR/app" "$TRACKSYNC_STATE_DIR/app/tmp"
sudo install -d -m 0700 "$TRACKSYNC_STATE_DIR/tls"
df -h "$TRACKSYNC_STATE_DIR"
```

`app`에는 SQLite DB와 그 저널, 재개용 업로드·청크, 요청 스풀이 들어간다. 이미지에서 사용하는 애플리케이션 내부 경로는 `/srv/tracksync`이다. `tls`에는 Caddy가 생성하고 관리하는 시연용 CA와 TLS 인증서가 들어간다. 원본 업로드와 청크는 작업이 끝나면 애플리케이션이 지운다. 중단으로 남은 오디오가 있다면 작업 상태를 확인한 후 보존 정책에 따라 처리한다.

## 모델, 비밀, HTTPS 설정

모델 디렉터리는 저장소 밖에 두고 아래 두 파일만 넣는다. `deploy/backend.Dockerfile`이 고정 SHA-256을 검사한 후 이미지에 설치한다. 배포 시 이 모델을 내려받기 위한 네트워크 연결은 필요하지 않다.

| 파일 | SHA-256 |
|---|---|
| `Cnn14_DecisionLevelMax.pth` | `dd3b4043a87d4ec13df8082c0fcfee3fb5084151808e47e060987a95eabdd142` |
| `class_labels_indices.csv` | `cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429` |

아티팩트 출처는 [PANNs 체크포인트 배포본](https://zenodo.org/records/3987831)과 [AudioSet 클래스 목록](https://storage.googleapis.com/us_audioset/youtube_corpus/v1/csv/class_labels_indices.csv)이다.

아래 예시의 인증된 도메인을 운영자가 관리하는 실제 시연 도메인으로 바꾼다. 접속자 PC에서 시연 도메인을 로컬 터널로 해석하고, 호스트 방화벽과 EC2 네트워크에서 SSH를 승인된 팀만 사용할 수 있도록 제한한다. 잠금 파일을 보존한 릴리스 체크아웃에서 이미지 태그를 커밋에 연결한다.

```bash
export COMPOSE_DISABLE_ENV_FILE=1
export TRACKSYNC_MODEL_DIR=/srv/tracksync-model
export TRACKSYNC_RELEASE_TAG="$(git rev-parse --short HEAD)"
export TRACKSYNC_HOST=demo.example.com
export TRACKSYNC_ORIGIN="https://${TRACKSYNC_HOST}:8443"
export TRACKSYNC_BIND_IP=127.0.0.1
export TRACKSYNC_HTTPS_PORT=443

dc() { docker compose -p tracksync-demo -f deploy/compose.yaml "$@"; }
```

승인된 비밀 저장소 또는 운영자 셸 환경으로 `SETLISTER_JWT_SECRET`, `SETLISTER_SESSION_SECRET`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`를 내보낸다. 두 서명 키는 각각 독립적으로 생성한 32바이트 이상 값이다. 최초 발급에는 `openssl rand -hex 32`를 사용할 수 있다. 기존 세션을 유지하려면 재시작 후에도 같은 키를 공급한다. 값을 커밋하거나 터미널에 출력하지 않는다. Compose 설정 검사는 `config --quiet`를 사용한다.

시연용 Google 웹 OAuth 클라이언트에 `https://demo.example.com:8443/api/auth/google/callback`을 등록한다. 실제 값은 `${TRACKSYNC_ORIGIN}/api/auth/google/callback`과 정확히 일치해야 한다. 테스트 대상 계정만 로그인할 수 있도록 테스트 사용자 설정을 적용한다. 실제 OAuth 검수 전에는 Google 키를 비워 둔 격리 스택에서 미설정 리디렉션을 확인할 수 있다. [Google 웹 서버 OAuth 가이드](https://developers.google.com/identity/protocols/oauth2/web-server)

## 빌드, 실행, 헬스 체크

```bash
dc config --quiet
dc build
dc run --no-deps --rm proxy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
dc up -d --no-build --wait
dc ps
dc cp proxy:/data/caddy/pki/authorities/local/root.crt ./tracksync-demo-root.crt
openssl x509 -in ./tracksync-demo-root.crt -noout -fingerprint -sha256
```

루트 인증서와 지문을 신뢰할 수 있는 경로로 시연자에게 전달한다. 참가자는 지문을 확인한 후 시연 기기나 브라우저 프로필에 공개 루트 인증서만 신뢰시킨다. `tls` 디렉터리는 서버에 둔다. 시연이 끝나면 참가자 기기에서 해당 루트 신뢰를 제거한다. [Caddy 내부 HTTPS](https://caddyserver.com/docs/automatic-https#local-https)

시연 기기에서 아래 터널을 열고 시연 도메인이 `127.0.0.1`로 해석되도록 로컬 이름 해석을 설정한다. 브라우저 주소는 `$TRACKSYNC_ORIGIN/login`이다. HTTPS 연결을 확인한 다음 승인된 Google 계정으로 로그인, 사용자 조회, 로그아웃을 한 번 왕복한다.

```bash
ssh -N -L 127.0.0.1:8443:127.0.0.1:443 demo-operator@private-ec2
```

```bash
curl --fail --cacert ./tracksync-demo-root.crt "$TRACKSYNC_ORIGIN/login" -o /dev/null
curl --fail --cacert ./tracksync-demo-root.crt "$TRACKSYNC_ORIGIN/api/health"
curl --silent --show-error --cacert ./tracksync-demo-root.crt \
  --output /dev/null --write-out '%{http_code}\n' "$TRACKSYNC_ORIGIN/api/auth/me"
```

로그인 페이지는 200, API 헬스는 200과 `{"status":"ok"}`를 반환한다. 비로그인 상태에서 사용자 조회는 401이다. 애플리케이션 파일 제한은 500 MiB다. 프록시는 multipart 헤더와 경계를 포함해 501 MiB까지 받는다.

## 운영 점검과 실측

- 동일 태그와 같은 마운트에서 서비스만 재시작하려면 `dc restart backend frontend proxy`를 실행한다. Compose 설정이나 런타임 환경을 바꾸면 `dc up -d --no-build --wait`로 컨테이너를 다시 만든다.
- 백엔드/프록시 진단은 `dc ps`, `dc logs --tail 100 backend frontend proxy`로 한다. 장시간 처리 중 재시작하면 업로드 원본이나 이미 기록한 청크에서 재개한다. 원본 수신이 끝나기 전에 끊긴 요청은 다시 제출한다. 청크 생성 전 끊긴 YouTube 작업은 새로 제출한다.
- 4 vCPU, 8 GiB RAM, 상태 전용 여유 공간 20 GiB를 첫 측정 구성으로 삼는다. 이미지 저장소와 빌드 캐시는 호스트의 별도 디스크 사용량으로 확인한다. 작업당 최대 2개 CPU 분석 프로세스가 뜬다. 동시 제출량은 검증한 부하에 맞춰 시연자가 제한한다.
- FFmpeg로 20초/660초 합성 WAV를 만든다. 예시는 `ffmpeg -f lavfi -i sine=frequency=220:duration=20 -ar 22050 -ac 1 demo-20s.wav`다. 승인된 VOD로 YouTube 제출도 1회 확인한다. 제출 응답부터 끝 상태까지 경과 시간, 오디오 길이 대비 배율, 성공 여부, 피크 메모리 및 디스크를 기록한다. 짧은 작업 1건과 동시 작업 2건, 긴 파일 재시작을 각각 실행한다.
- 측정 중 `docker stats`와 `sudo du -sk "$TRACKSYNC_STATE_DIR/app"`를 주기적으로 기록한다. 요청 스풀, 업로드 원본, 추출 청크가 동시에 존재할 수 있으므로 단일 파일 크기보다 많은 공간이 필요하다. `df -h`와 컨테이너의 종료 원인도 확인한다. 상태 확인은 `GET /api/jobs/{jobId}` 및 UI를 사용한다. 격리 재시작 검증은 `segmenting`을 확인한 후 `dc kill -s SIGKILL backend`와 `dc up -d --no-build --wait backend`를 실행한다. `done`, 기존 결과 조회, 작업 디렉터리 정리를 확인한다.

## 일관된 백업과 복원

먼저 시연 접속을 멈춘다. 백엔드와 프록시의 쓰기를 중단한 뒤 앱과 TLS 상태를 같이 백업한다. 원본, DB와 TLS 키가 들어갈 수 있으므로 운영자만 접근하는 암호화 저장소에 둔다. 서명 키와 Google 자격 증명은 기존 승인된 비밀 저장소에서 복구한다.

```bash
dc stop proxy backend frontend
mountpoint -q "$TRACKSYNC_STATE_DIR" || exit 1
# BACKUP_DIR은 운영자가 준비한 별도 보안 저장소.
backup="$BACKUP_DIR/tracksync-$(date -u +%Y%m%dT%H%M%SZ).tar"
sudo install -m 0600 /dev/null "$backup"
sudo tar -C "$TRACKSYNC_STATE_DIR" -cpf "$backup" app tls
sudo tar -tf "$backup" >/dev/null
dc up -d --no-build --wait
```

복원은 별도로 마운트한 빈 경로에서 수행한다. `tar`로 소유권을 복원하고, 앱을 시작하기 전에 DB 무결성을 확인한다.

```bash
mountpoint -q "$RESTORE_DIR" || exit 1
test ! -e "$RESTORE_DIR/app" && test ! -e "$RESTORE_DIR/tls" || exit 1
sudo tar --numeric-owner -C "$RESTORE_DIR" -xpf "$backup"
sudo sqlite3 -readonly "$RESTORE_DIR/app/setlister.db" 'PRAGMA integrity_check;'
dc down
export TRACKSYNC_STATE_DIR="$RESTORE_DIR"
dc up -d --no-build --wait
```

무결성 결과가 `ok`이고 원래 루트 인증서로 헬스 및 이전 작업을 조회할 수 있어야 한다. 별도 환경에서 검증할 경우 Compose 프로젝트명과 게시 포트도 바꾼다. 두 개의 API 인스턴스가 동일 상태 경로를 쓰면 안 된다.

## 중단 및 복귀

헬스 실패, 재시작 후 작업 손실, 권한 오류, 모델 검증 실패, OOM 또는 디스크 부족이면 신규 제출을 중단하고 `dc stop proxy backend frontend`로 쓰기를 멈춘다. 진단용으로 상태 경로를 보전하고 현재 설정과 이미지 태그를 기록한다.

직전 검증 태그와 그에 맞는 체크아웃으로 되돌린다. 업로드 저장 형식이 달라지는 버전으로 복귀하거나 DB 무결성이 깨졌으면 직전 정상 백업을 별도 경로에 복원해 그 경로로 시작한다. 복원 시점 이후의 작업은 원래 경로의 백업에만 남으므로 운영자가 시연자에게 알려야 한다. 이전 이미지가 호스트에 있는 상태에서 `dc up -d --no-build --wait`를 실행하고 TLS·헬스·기존 작업을 다시 확인한 뒤 시연 접근을 연다.

## GCP 릴리스와 메일 설정

[수동 릴리스 워크플로](../.github/workflows/release.yml)는 `main`의 같은 커밋에서 push CI가 성공한 경우에만 배포한다. [대상 선택](gcp/target.sh)과 DNS를 확인한 뒤 IAP를 통해 릴리스 파일과 환경변수를 전달한다. 아카이브에는 `deploy/`와 `scripts/live_tracking.py`가 들어간다. 로컬 통합 브랜치를 병합하는 것만으로는 VM이 갱신되지 않는다.

[release.sh](gcp/release.sh)가 [release-compose.sh](gcp/release-compose.sh)를 불러와 아래 순서로 설정을 적용한다. 두 대상 모두 Compose 프로젝트 이름은 `tracksync`다.

| 대상 | VM | 적용 순서 |
|---|---|---|
| 공통 | 각 대상 VM | [기본 구성](compose.yaml) → [SMTP](compose.smtp.yaml) → [GCP](gcp/compose.yaml) |
| `test` (Dev) | `tracksync-test` | 공통 구성 → [SQLite 기반 MLflow](compose.mlflow.yaml) → [분석 기록](compose.tracking.yaml) → [PO 토큰 제공기](compose.youtube-pot.yaml) → (번들이 있으면) [곡명 추천](compose.recognition.yaml) |
| `production` | `tracksync-prod` | 공통 구성만 적용 |

릴리스 스크립트는 상태 디스크 마운트와 배포 잠금을 확인한 뒤 구성을 검사하고 이미지를 빌드한다. 완료되지 않은 작업이 있으면 컨테이너 교체를 연기한다. 교체 후에는 `/api/health`와 `/login`을 검사한다. 이 스크립트는 자동 백업을 수행하지 않는다. Dev 배포 전에는 [백업과 복구](#백업과-복구) 절차를 따르도록 한다.

### SMTP와 배포 준비 상태

- GitHub Actions 변수로 `SETLISTER_SMTP_HOST`, `SETLISTER_MAIL_FROM`을 전달한다. `SETLISTER_SMTP_PORT` 기본값은 587이다.
- 시크릿으로 `SETLISTER_SMTP_USER`, `SETLISTER_SMTP_PASSWORD`를 전달한다. 호스트, 발신자, 계정, 비밀번호 중 하나라도 비면 Compose 검증이 실패한다. 백엔드에만 설정을 전달하고 STARTTLS를 강제한다.
- Dev에서 사용자가 Google 로그인과 메일 발송을 확인했다. 비밀번호 재설정 완료 여부와 운영 메일 발송은 별도로 확인해야 한다.
- 2026-12-25 점검 시 GitHub API에서 저장소와 `test` 환경의 Actions 변수와 시크릿은 각각 0개로 조회됐다. `production` 환경 조회는 404였다. 기존 VM의 설정과 GitHub 배포 설정은 관리 위치가 다르다. 배포 전 [준비 상태 검사](gcp/readiness.sh)로 대상 환경의 승인자, 배포 계정, 필수 설정과 DNS를 다시 확인한다.

## Dev MLflow 실시간 기록 (개발 서버 전용)

Dev 서버에서만 쓰는 MLflow 추적 서버와 백엔드 실시간 기록 절차다. 시연 스택(`tracksync-demo`)에는 붙이지 않는다.
YAML의 기준은 [117 계약 2절](../specs/117-tracking-dev-compose/contract.md)(`environment`는 [121 계약](../specs/121-mlflow-job-execution-off/contract.md)이 대체), [`compose.mlflow.yaml`](compose.mlflow.yaml),
활성화 오버레이 [120 계약 3절](../specs/120-tracking-dev-activation/contract.md)과 [`compose.tracking.yaml`](compose.tracking.yaml)이다. 출처는 [089 계약 8절](../specs/089-mlflow-service-tracking/contract.md)이다.

> **과거 배포 기록 (2026-12-24)** 기존 Dev VM의 Compose 프로젝트 `tracksync`에 후보 `6bc4da9`(전체 40자 SHA 태그)를 배포했다. 운영 서버 변경, 새 VM, push는 없었다.
> 로그인 페이지와 `/api/health`가 HTTP 200을 반환했다. 해당 배포 검증에서는 실제 계정 로그인과 신규 업로드를 실행하지 않았다.
> 이 배포는 저장소에 없는 서버 전용 `compose.dev-runtime.yaml`을 하나 더 붙여 `MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false`를 넣었다. 121부터 같은 값이 `compose.mlflow.yaml`에 들어 있다(아래 "자원").
> 118은 프런트 `pnpm test` 485/486(시간 초과 1건)으로 Done이 아니며, 이 배포는 Dev에 한한 예외다([118 검증 기록](../specs/118-dev-release-compatibility/spec.md)).

### Dev 호스트 전제

- 호스트 준비는 위 "호스트와 마운트"·"모델, 비밀, HTTPS 설정"과 같다. Docker Engine·Compose v2.17 이상·`sqlite3`·`openssl`·`systemd-creds`(systemd 250 이상), 마운트된 `$TRACKSYNC_STATE_DIR`의 `app`, `tls`, 고정 SHA-256 두 파일을 넣은 `TRACKSYNC_MODEL_DIR`이 필요하다.
- 서명 키, Google OAuth, SMTP 자격 증명은 배포 환경에서 공급한다. 선택 시크릿 `SETLISTER_YOUTUBE_API_KEY`는 오디오 조회 실패 시 YouTube 영상 제목을 확인하는 데 쓴다.
- 마운트된 상태 디스크에 `mlflow/`가 없으면 Dev 릴리스가 생성한다. 기존 호스트의 `/opt/tracksync/tracking-salt.cred`를 복호화할 수 없거나 값이 32자 미만이면 배포가 중단된다. 최초 설치 시 아래 고정 salt 절차를 먼저 완료한다.

### 수동 구성 확인

릴리스와 동일한 순서로 파일을 결합한다. 수동으로 Compose를 실행할 때는 상태 디스크의 `mlflow/` 디렉터리를 먼저 준비한다. 서버 아카이브에는 Git 이력이 없으므로 `TRACKSYNC_RELEASE_TAG`에 배포할 전체 커밋 SHA를 지정한다. 워크플로에서는 `GITHUB_SHA`를 전달한다.

```bash
export COMPOSE_DISABLE_ENV_FILE=1
# 운영자가 먼저 넣는 값(아래 줄은 비어 있으면 멈춘다): 상태·모델 경로, 로컬 후보의 전체 40자 SHA
: "${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}" "${TRACKSYNC_MODEL_DIR:?set TRACKSYNC_MODEL_DIR}"
: "${TRACKSYNC_RELEASE_TAG:?set TRACKSYNC_RELEASE_TAG to the full candidate SHA}"
mountpoint -q "$TRACKSYNC_STATE_DIR" || exit 1
# 고정 salt를 config보다 먼저 넣는다(아래 "고정 salt"). compose.tracking.yaml이 비어 있으면 거절한다
SETLISTER_TRACKING_SALT="$(sudo systemd-creds decrypt --with-key=host --name=tracking-salt /opt/tracksync/tracking-salt.cred -)" || exit 1
export SETLISTER_TRACKING_SALT
dct() {
  docker compose -p tracksync -f deploy/compose.yaml -f deploy/compose.smtp.yaml -f deploy/gcp/compose.yaml -f deploy/compose.mlflow.yaml -f deploy/compose.tracking.yaml "$@"
}
dct config --quiet
```

- 121 이전 릴리스(`6bc4da9` 포함)를 다시 올릴 때는 맨 뒤에 서버 전용 `-f deploy/compose.dev-runtime.yaml`을 붙인다. 121 이후 릴리스는 이 값이 저장소 오버레이에 있으므로 그 파일이 없어도 된다.
  서버 파일에 다른 내용이 있는지는 저장소에서 확인하지 않았으므로, 빼기 전에 **합성값만 넣은 별도 셸**에서 넣은 경우와 뺀 경우의 `config` 출력을 비교한다. 실제 비밀이 든 `config` 출력은 저장하거나 공유하지 않는다.
- 롤아웃 전 확인(120 계약 4·5절): 서버 순서 그대로의 오프라인 `config` 병합에서 `backend`의 `command`·환경 네 키·읽기 전용 런처 바인드만 바뀐다(배포 식별자 `6bc4da9` 배포 전 합성값으로 통과).
  아카이브의 런처와 앱 소스 파일 해시가 후보와 같고(`6bc4da9` 때 359개 일치), 실행 중 이미지의 태그와 이미지 ID가 그 후보 빌드와 같다.
- 배포 잠금을 걸고 활성 분석이 0건인지 확인한 뒤 아래 "백업과 복구"의 백업을 먼저 만든다.
- 기록을 끄려면 `-f deploy/compose.tracking.yaml`을 빼고 다시 만든다. 백엔드는 이미지 CMD로 돌아가고 기록이 꺼진다(120 R9).

### 고정 salt

분석 키는 `SETLISTER_TRACKING_SALT`로 만든 가명이다. 값이 바뀌면 같은 분석이 다른 키가 되어 실시간 기록과 소급 등록의 중복 방지가 깨진다. 그래서 **한 번 만들고 재배포마다 같은 값을 쓴다**(120 G3).

- 서버에서 한 번만 무작위로 만들고(UTF-8 32바이트 이상), `systemd-creds`로 호스트 키 암호화한 자격 증명 파일(0600)로 보관한다.
- 기동할 때 복호화해 셸 환경의 `SETLISTER_TRACKING_SALT`로만 넘긴다. 명령 기록·로그·Compose 파일·저장소에 남기지 않고 출력하지 않는다.
- 호스트 키 저장소가 있는 디스크에 OS 수준 암호화가 감지되지 않았다는 경고가 있었다. VM을 바꿀 때는 자격 증명 파일과 호스트 키를 함께 옮겨야 같은 salt를 복호화할 수 있다.

최초 한 번만 만든다. 파일이 이미 있으면 아무것도 하지 않으므로 다시 실행해도 기존 salt를 덮어쓰지 않는다.

```bash
cred=/opt/tracksync/tracking-salt.cred
if sudo test ! -e "$cred"; then
  openssl rand -hex 32 | sudo systemd-creds encrypt --with-key=host --name=tracking-salt - "$cred"
  sudo chmod 0600 "$cred"
fi
```

배포할 때마다 위 "적용 순서"의 `systemd-creds decrypt --with-key=host` 줄로 같은 값을 넣는다. 새로 만들지 않는다.

### loopback과 IAP 접속

- 게시 포트는 VM loopback `127.0.0.1:15000` → 컨테이너 `5000` 하나다. 공개 도메인·Caddy를 거치지 않는다(`Caddyfile`은 `mlflow`로 보내지 않는다).
- 허용 Host는 `mlflow:5000`·`127.0.0.1:5000`·`localhost:15000`·`127.0.0.1:15000`, 허용 CORS Origin은 `http://localhost:15000`·`http://127.0.0.1:15000`뿐이다.
  `TRACKSYNC_HOST`·와일드카드는 없다. V2에서 Host `evil.invalid`·`synthetic.invalid`는 403, Origin `https://evil.invalid`는 400이었다. `/version`은 Host 검사 예외다(healthcheck 경로).
- 관리 UI는 운영자 PC에서 IAP 경유 SSH 포트 포워딩으로 연다. 아래 명령이 실행 중일 때만 접속된다. VM loopback에만 열려 있으므로 `start-iap-tunnel`이 아니라 SSH `-L`을 쓴다.

```bash
# 운영자 PC의 저장소 루트에서 Dev 접근 권한이 있는 gcloud 계정으로 실행
source deploy/gcp/target.sh
select_target test
gcloud compute ssh "$instance" --project="$project" --zone="$zone" \
  --tunnel-through-iap -- -N -o ExitOnForwardFailure=yes -L 127.0.0.1:15000:127.0.0.1:15000
# 브라우저: http://localhost:15000
```

  필요 권한은 `roles/iap.tunnelResourceAccessor`와 SSH 로그인 권한이고, 방화벽은 tcp:22를 `35.235.240.0/20`에서만 허용한다.
  로컬 포트 15000은 허용 Host·Origin과 묶여 있다. 바꾸려면 오버레이와 117 정적 테스트를 함께 바꾼다.

### 상태 디렉터리와 소유자

- MLflow: `$TRACKSYNC_STATE_DIR/mlflow`를 컨테이너 `/mlflow`에 바인드한다(`create_host_path: false` — 없으면 시작에 실패한다). `mlflow.db`(SQLite 메타데이터)와 `artifacts/`가 이 안에 생긴다.
  V2에서 고정 이미지의 기본 사용자는 UID·GID `0:0`이었다. 아래 생성 명령도 그 소유자를 쓴다.
- 백엔드 outbox: 경로 변수를 두지 않는다(120 D5). 실시간 outbox는 컨테이너 `/srv/tracksync/tracking/outbox.db`, 소급 등록 outbox는 같은 디렉터리의 `backfill-outbox.db`다.
  호스트에서는 `$TRACKSYNC_STATE_DIR/app/tracking/` 아래에 있고 앱 백업(`app`)에 함께 들어간다.
- 런처 `scripts/live_tracking.py`는 사용자 `10001`이 읽을 수 있어야 한다(120 G2). `6bc4da9` 배포에서 읽기 권한, `--dev` 인자, 열린 `outbox.db`를 확인했다.

```bash
mountpoint -q "$TRACKSYNC_STATE_DIR" || exit 1
sudo install -d -m 0750 -o 0 -g 0 "$TRACKSYNC_STATE_DIR/mlflow" "$TRACKSYNC_STATE_DIR/mlflow/artifacts"
```

### 자원

- 제한은 `mem_limit: 1g`·`cpus: 1.0`·`pids_limit: 256`, `restart: unless-stopped`, 로그 `json-file` 10m×3이다.
- **기본 설정으로는 1 GiB에서 OOM이 났다.** V2 로컬 표본은 1022/1024/1024 MiB였고, Dev 첫 격리 시험에서는 1 GiB 한도로 MLflow가 종료됐다.
  서버 자체 작업 실행을 끄는 `MLFLOW_SERVER_ENABLE_JOB_EXECUTION: "false"`를 넣자(기록 전송은 그대로) 격리 373~376 MiB, 실제 등록 뒤 395.9 MiB / 1 GiB였다.
  세 컨테이너는 healthy, `OOMKilled=false`, 재시작 0이었다. 이 값은 121부터 `compose.mlflow.yaml`에 있다.
- 121 오버레이(`d42ae57`) 로컬 격리 확인(서버 측정과 별개): 게시 포트 없음, 합성 named volume에서 기동·강제 재생성·재시작 각각 379 / 367.9 / 361.8 MiB / 1 GiB였다.
  매번 Run과 artifact가 남았고 `OOMKilled=false`였으며 Host·Origin 검사도 V2와 같았다. 확인 뒤 컨테이너와 볼륨은 지웠다.
- 장시간 부하는 측정하지 않았다(106 C4 잔여). 한도를 올리려면 Dev 관측 근거와 사용자 결정이 필요하다(117 D4).

### 백업과 복구

2026-12-25에 Dev VM에서 아래 설정을 적용했다. VM을 새로 만들 때는 상태 디스크의 `mlflow-backups/config/`에 보관한 스크립트와 systemd 유닛을 복원해야 한다. 릴리스 스크립트에서 설치하지 않는다.

- `tracksync-mlflow-backup.timer`가 매일 한국 시간 02시 30분에 실행된다. VM이 꺼져 일정을 놓치면 다음 시작 때 실행한다. `/usr/local/sbin/tracksync-mlflow-backup`이 SQLite 온라인 사본과 결과 파일을 검증한 뒤 `$TRACKSYNC_STATE_DIR/mlflow-backups/`에 최신 두 세대를 보관한다. 변경되지 않은 결과 파일은 백업끼리 공유한다.
- Dev 상태 디스크의 자동 스냅샷은 한국 시간 03시부터 생성되며 보관 기간은 7일이다. 수동 스냅샷은 이 만료 정책의 적용을 받지 않는다.
- 별도 복원 디스크를 읽기 전용으로 연결하고 백업을 임시 경로에 복사해 SQLite 무결성, 결과 파일 5,237개와 격리된 MLflow 서버에서 Run 52건을 확인했다. 기존 Cloud SQL과 Cloud Run은 정리했고 GCS 원본은 보존했다. 이 검사는 Dev의 MLflow 데이터에 한정된다.


배포 전에 앱 상태(위 "일관된 백업과 복원")와 MLflow 상태를 따로 백업한다. 두 outbox는 앱 `tar` 백업에도 들어가지만, 배포 직전 사본은 아래처럼 SQLite 온라인 백업으로 하나씩 받는다.
사본은 root만 접근하는 기존 보안 디렉터리 `BACKUP_DIR`에 둔다. 검사가 하나라도 실패하면 배포하지 않는다.

```bash
: "${BACKUP_DIR:?set BACKUP_DIR}" "${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}"
# 운영자만 쓰는 기존 디렉터리여야 한다(root 소유, 그룹·기타 권한 없음)
sudo test -d "$BACKUP_DIR" && [ "$(sudo stat -c '%U %a' "$BACKUP_DIR")" = "root 700" ] || exit 1
ts="$(date -u +%Y%m%dT%H%M%SZ)"
backup_one() {  # 원본이 있을 때만 읽기 전용으로 열어 사본을 만들고 검사한다(없는 원본을 만들지 않음)
  src="$1" dst="$BACKUP_DIR/$2-$ts.db"
  sudo test -f "$src" || { echo "skip $2 (none)"; return 0; }
  sudo sqlite3 -readonly "$src" ".backup '$dst'" &&
    sudo chmod 0600 "$dst" &&
    [ "$(sudo sqlite3 -readonly "$dst" 'PRAGMA quick_check;')" = ok ]
}
backup_one "$TRACKSYNC_STATE_DIR/app/setlister.db" setlister || exit 1
backup_one "$TRACKSYNC_STATE_DIR/app/tracking/outbox.db" outbox || exit 1
backup_one "$TRACKSYNC_STATE_DIR/app/tracking/backfill-outbox.db" backfill-outbox || exit 1
backup_one "$TRACKSYNC_STATE_DIR/mlflow/mlflow.db" mlflow || exit 1
sudo install -m 0600 /dev/null "$BACKUP_DIR/mlflow-artifacts-$ts.tar"
sudo tar -C "$TRACKSYNC_STATE_DIR" -cpf "$BACKUP_DIR/mlflow-artifacts-$ts.tar" mlflow/artifacts || exit 1
```

- `6bc4da9` 배포에서는 앱 DB 사본(0600, `quick_check` ok), 이전 이미지 목록, `config` 출력, 새 이미지 ID를 배포별 백업 디렉터리에 두었다. 이전 릴리스 디렉터리와 이미지는 지우지 않았다.
- **복구**: 활성 분석이 없을 때 이전 릴리스 경로와 이전 SHA 태그, 앞 세 Compose 파일과 기존 비밀 환경으로 `backend`·`frontend`만 다시 만든다(`up -d --no-build`).
  DB를 자동으로 되돌리지 않는다. outbox 파일은 지우지 않고 보존한다(106 C2). DB 복원이 필요하면 위 "중단 및 복귀"대로 별도 경로에 복원한다.
- 이 복구 절차는 별도 임시 DB에서만 확인했다. 추적 설정을 뺀 기동에서 uvicorn 헬스, outbox 보존, `quick_check`가 통과했다. 실서비스 전체 복구는 실행하지 않았다.
- V2에서 강제 재생성(`up -d --force-recreate mlflow`)과 재시작 뒤 같은 Run과 artifact 바이트가 남았다(named volume 기준).

### 소급 등록과 멈춘 행

기존 분석은 재분석 없이 [119](../specs/119-tracking-backfill-register/spec.md) CLI로 하나씩 등록한다. 추적 환경이 있는 `backend` 컨테이너 안에서 실행한다.
같은 salt를 쓰면 다시 실행해도 중복 Run이 생기지 않는다.

```bash
# 1단계: 읽기 전용 확인. 쓰기·네트워크 전송 없음, 출력은 개인정보 없는 JSON
: "${SOURCE_ID:?set SOURCE_ID to the analysis id}"
dct exec backend python -m setlister.pipeline.backfill --source-id "$SOURCE_ID"   --database /srv/tracksync/setlister.db --dry-run
```

1단계가 `ready`이고 백업을 마친 뒤, 등록을 승인받은 분석에만 2단계를 실행한다.

```bash
# 2단계: 승인된 등록. 소급 outbox에 쓰고 MLflow로 보낸다
: "${SOURCE_ID:?set SOURCE_ID to the analysis id}"
dct exec backend python -m setlister.pipeline.backfill --source-id "$SOURCE_ID"   --database /srv/tracksync/setlister.db --register --outbox /srv/tracksync/tracking/outbox.db
```

- `--outbox`에는 실시간 outbox를 준다. CLI는 그 파일을 읽기만 하고(같은 키의 실시간 행이 있으면 거절), 쓰기는 같은 디렉터리의 `backfill-outbox.db`에만 한다.
- 멈춘 행은 [114](../specs/114-tracking-outbox-inspect/spec.md) 조회 CLI로 보고, 실시간 행은 [115](../specs/115-tracking-outbox-requeue/spec.md) requeue CLI(실행 전 자체 백업), 소급 행은 `--register --retry-stopped`로만 다시 보낸다. 자동 폐기나 자동 재시도는 없다.
- `6bc4da9` 배포에서 분석 1건을 `--dry-run` ready(artifact 11개 계획) 뒤 등록해 `finalized`를 확인했다. MLflow 지표 66개가 DB·API 값과 일치했다. 과거 분석이라 Run의 커밋 태그는 `unknown`이다.

### Dev 확인 결과와 남은 확인 (G-Z6)

| 확인 | 결과 |
|---|---|
| 실행 상태 | MLflow 3.18.2·백엔드·프런트 healthy, `OOMKilled=false`, 재시작 0. 비활성 경고·전송 오류 로그 없음. 다만 `tracking enabled` INFO 문구는 로그에서 찾지 못했다 |
| 새 분석 기록(G5) | 격리 임시 DB·모의 음성 처리·실제 이미지와 MLflow 조합에서 Run 두 개 `FINISHED`, `tracksync.git_sha`가 릴리스와 일치. 실제 사용자 신규 업로드는 실행하지 않았다 |
| MLflow 중단(G6) | **모의로만 확인.** 실제 MLflow 중지는 자동 승인 정책이 막았다. 테스트 앱 안에서 이름 해석 실패를 재현해 분석 완료 → `pending` → 복구 뒤 `finalized`를 확인했다. 실서비스 MLflow를 멈춘 확인은 남아 있다 |
| 롤백(G7) | **격리 확인만.** 별도 임시 DB에서 추적 설정을 뺀 기동을 확인했다. 실서비스 롤백은 실행하지 않았다 |
| 자원(G8·106 C4) | 395.9 MiB / 1 GiB. 장시간 부하는 미측정 |

다음 Dev 배포에서는 새 분석을 한 건 제출하고 MLflow Run의 상태와 `tracksync.git_sha`가 배포한 커밋에 맞는지 확인한다. [로컬 배포 구성 검사](../tests/check_sqlite_release.sh)는 Compose 병합 결과와 자격 증명 누락 시 중단을 검사한다. 실제 메일 전송과 VM 기록은 이 검사의 범위에 포함되지 않는다.

## Dev 곡명 추천 (개발 서버 전용)

[123](../specs/123-dev-song-suggestions/spec.md). Dev(`test` 대상)에서만 노래 후보마다 CLEWS Top 3 곡명 추천과 cosine 점수를 저장한다. 곡명은 사용자가 결과 화면에서 골라야 들어간다(자동 채움 없음).
운영(`production`, e2-micro)은 켜지 않는다. CLEWS 체크포인트와 iTunes 프리뷰 파생 레퍼런스 벡터는 **Dev 비공개 테스트 한정**으로 사용을 확인했다(2026-12-26). 운영 활성화 전에 다시 검토한다.

### 켜지는 조건

[`release-compose.sh`](gcp/release-compose.sh)의 `test` 가지가 `$TRACKSYNC_STATE_DIR/recognition/` 아래에서 `clews-140` → `clews-129` → `clews-127` → `clews-069` 순으로 처음 있는 번들 하나를 골라 `TRACKSYNC_RECOGNITION_BUNDLE`로 내보내고 [`compose.recognition.yaml`](compose.recognition.yaml)을 붙인다(128·129·140). 모두 없으면 OFF.
오버레이는 backend에 `SETLISTER_RECOGNITION_MODE=suggest`, 번들 경로, 사용권 값 두 개를 넣고 번들을 `/opt/tracksync/recognition/<번들 이름>`에 읽기 전용으로 마운트한다.
서비스는 번들 폴더 이름으로 고정 해시 표를 고른다(`bundle.BUNDLE_HASHES`). 모르는 이름이면 `bundle_invalid`로 OFF와 같이 동작한다.
추론은 backend 컨테이너 안의 격리 자식 프로세스(100)에서 CPU로 돈다. 첫 분석의 finalize 때 모델을 올린다(로드 상한 120초, 창당 상한 20초).
노래 후보마다 트랙 앞 min(트랙 끝, 2분)의 0·20·…·100초 위치 20초 창을 따로 비교하고 곡별 최고 점수로 Top 3를 고른다(129). 점수 0.80 미만은 "확신 낮음"이다(140).

### 번들 올리기

1. 운영자 PC에서 로컬 번들의 `FILE_HASHES` 8개 파일만 스테이징한다. 로컬 번들의 `code/**/__pycache__`는 `verify_bundle`이 거절하므로 올리지 않는다.
2. 비공개 GCS 버킷(서울 리전, 균일 접근, 공개 차단)에 올린다.
3. Dev VM에는 버킷 하나만 읽는 서비스 계정 `tracksync-test-recognition`(`roles/storage.objectViewer`, 버킷 `gs://tracksync-516502-recognition` 한정)이 붙어 있다(2026-12-26, gcloud로 VM 정지 → `set-service-account --scopes=cloud-platform` → 시작, 약 70초). VM에서 `gcloud storage cp -r gs://tracksync-516502-recognition/clews-069 <staging>`로 받는다.
   **Terraform 차이**: 이 계정 연결은 [main.tf](gcp/main.tf)에 없다. 이 PC에는 Terraform 상태 파일이 없고, `main.tf`의 `tracksync-test-release` 계정도 실제 프로젝트에 없다. 상태를 찾기 전에는 `terraform apply`를 하지 않는다.
   되돌리기: 버킷 IAM에서 계정 바인딩 제거 → VM 정지 → `gcloud compute instances set-service-account tracksync-test --no-service-account --no-scopes` → 시작.
4. VM에서 받은 스테이징 디렉터리를 검증·게시한다. SHA가 하나라도 다르거나 `code/` 아래 파일이 3개가 아니면 아무것도 게시하지 않는다.

```bash
sudo TRACKSYNC_STATE_DIR=/srv/tracksync-state bash deploy/gcp/install-recognition-bundle.sh /path/to/staging/clews-069
# installed /srv/tracksync-state/recognition/clews-069  (디렉터리 0750·파일 0640·root:10001, 이전 번들은 clews-069.previous)
```

중간에 실패해 `recognition/.clews-069.new`가 남으면 내용을 확인하고 지운 뒤 다시 실행한다.

**clews-127 (128, 채널 이력 확장 478곡)**: 069와 다른 파일은 `catalog.json`·`references.npz` 두 개뿐이라 GCS를 거치지 않는다.
운영자 PC에서 두 파일만 VM 홈으로 `scp`하고, VM에서 설치된 `clews-069`의 나머지 6개 파일과 합쳐 스테이징한 뒤 이름을 넘긴다.

```bash
sudo TRACKSYNC_STATE_DIR=/srv/tracksync-state bash deploy/gcp/install-recognition-bundle.sh /path/to/staging/clews-127 clews-127
```

**clews-129 (129, 셋리스트 재해석·오디오 검증 517곡)**: 127과 같은 방법이다. 이름만 `clews-129`로 넘긴다.

```bash
sudo TRACKSYNC_STATE_DIR=/srv/tracksync-state bash deploy/gcp/install-recognition-bundle.sh /path/to/staging/clews-129 clews-129
```

**clews-140 (140, 5,915곡 — 채널·Dev 방송·노래방 차트·확인된 가수 인기곡, 137~139 도구로 만듦)**: 같은 방법, 이름만 `clews-140`. references.npz 47 MB.

```bash
sudo TRACKSYNC_STATE_DIR=/srv/tracksync-state bash deploy/gcp/install-recognition-bundle.sh /path/to/staging/clews-140 clews-140
```

### 실측 기준과 롤백

켜기 전 Dev VM에서 모델 로드 ≤ 120초, 창당 추론 중앙값 ≤ 10초·최대 < 20초, PANNs 워커 2개와 겹친 backend 최대 메모리 ≤ 6.5 GiB를 확인한다. 하나라도 넘으면 켜지 않는다.
이 PC(i7-7700, CPU)에서 같은 번들로 잰 참고값은 로드 2~6초, 첫 창 9.5초(워밍업), 이후 창 약 1초다(123 T10).

롤백은 `sudo mv $TRACKSYNC_STATE_DIR/recognition/clews-069 $TRACKSYNC_STATE_DIR/recognition/clews-069.off` 뒤 같은 릴리스를 다시 적용하는 것이다. 오버레이가 빠지고 OFF가 된다.
`clews-140`만 `clews-140.off`로 바꾸면 129로, `clews-129`까지 바꾸면 127로, `clews-127`까지 바꾸면 069로 돌아간다. 여러 창 비교(129)와 0.75 기준은 코드라 번들 이름으로 되돌아가지 않는다. 되돌리려면 이전 릴리스(128, `414dbc9`)를 다시 적용한다.
이미 저장된 추천과 점수는 남는다. 점수 칸(`track_song_suggestions.score`)은 앱 시작 때 없으면 더해진다(기존 행은 NULL).
[로컬 검사](../tests/check_recognition_release.sh)는 오버레이가 붙는 조건과 설치 스크립트의 실패 경로를 VM·컨테이너 없이 확인한다.

### Dev 수동 릴리스 (123·124·125)

`release.yml`은 `main`만 배포하므로 PR 후보는 운영자가 수동으로 올린다(2026-12-26 사용자 결정). 운영 PC가 Windows면 아카이브를 `git -c core.autocrlf=false -c core.eol=lf archive`로 만든다(CRLF면 VM 셸 스크립트가 깨진다).
워크플로와 같은 파일 목록을 `/opt/tracksync/releases/<전체 SHA>-dev`에 풀고, VM 안에서 지금 backend 컨테이너 환경의 비밀 키(워크플로가 넘기는 10개)를 셸 환경으로만 읽어 `TRACKSYNC_RELEASE_TAG=<전체 SHA> bash deploy/gcp/release.sh test`를 실행한다. 비밀은 운영 PC로 가져오거나 출력하지 않는다.

## Dev YouTube PO 토큰 제공기 (개발 서버 전용)

[125](../specs/125-youtube-pot-provider/spec.md). Dev VM IP는 데이터센터 대역이라 YouTube가 자주 봇 확인(`Sign in to confirm you're not a bot`)을 요구한다. 앱 로그에는 `YouTube lookup: access`, `yt-dlp failed to download: access`로 남는다.
[124](../specs/124-yt-dlp-refresh/spec.md)에서 yt-dlp를 `2026.12.12`로 올렸고, 125는 브라우저 검증 토큰(PO 토큰)을 만드는 [`bgutil-ytdlp-pot-provider`](compose.youtube-pot.yaml) 컨테이너 `pot`을 Dev에만 붙인다.

- 이미지에는 플러그인 `bgutil-ytdlp-pot-provider==2.0.2`(해시 고정)가 운영·Dev 모두 들어간다. 제공기가 없는 운영에서는 토큰 없이 평소대로 동작한다(125 사전 실측).
- `pot`: 공개 포트 없음, 읽기 전용 파일시스템, 권한 전부 제거, 256 MiB·CPU 0.5. backend는 `pot`이 healthy일 때 뜬다.
- backend는 [`yt-dlp-pot.conf`](yt-dlp-pot.conf)를 `~/yt-dlp.conf`로 읽기 전용 마운트해(`~/.config` 아래에 붙이면 Docker가 그 폴더를 root 소유로 만들어 matplotlib가 설정 폴더를 못 만든다) `http://pot:4416`에서 토큰을 받는다. 시스템 설정 `/etc/yt-dlp.conf`(`--js-runtimes node`)도 함께 읽힌다.
- 확인: `docker logs tracksync-pot-1`에 `Generating POT for …` 줄이 생긴다. 토큰은 몇 시간짜리이고 계정·쿠키와 무관하다.
- 끄기: `release-compose.sh`의 `test` 가지에서 오버레이 줄을 빼고 다시 릴리스한다. 그래도 자주 막히면 다음 단계는 다운로드만 가정용 IP로 내보내는 방법(D1, 집 PC Tailscale 출구)이다.
