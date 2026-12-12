# TrackSync 비공개 Linux 시연

단일 x86-64 Linux 호스트에서 Compose로 백엔드 1개, Next.js 1개, Caddy 1개를 실행한다. Caddy만 호스트에 HTTPS를 게시한다. 기본 접속 경로는 SSH 터널이다. 브라우저는 같은 출처의 `/api`를 사용한다. 분석에는 CPU PANNs를 사용하고, 곡명은 시연자가 결과 화면에서 직접 확인하고 확정한다.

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
