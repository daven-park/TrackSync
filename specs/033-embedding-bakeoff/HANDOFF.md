# 033 인계 — 이 브랜치의 목표와 멈출 지점

이 파일은 **어떤 에이전트·LLM이든**(Claude, Codex, 그 밖) 이 브랜치를 받아서 다시 설명받지 않고 목표까지 작업하기 위한 지침이다.
사람이 직접 할 때도 같은 순서를 따른다.

## 목표 (여기까지 하고 멈춘다)

**스펙 033을 `status: Done`으로 끝내고 브랜치를 push한다.** 구체적으로:

1. [tasks.md](tasks.md)의 T3~T11을 순서대로 끝낸다(태스크 하나 = 커밋 하나, 체크박스 갱신).
2. 네 모델(`chroma@0`, Discogs-VINet, CQTNet, CLEWS)을 정답표 전체로 재고 [spec.md](spec.md) R9 결정 규칙으로 승자를 정해
   `data/spike-033/results.json`(커밋)과 DESIGN.md 3장에 기록한다. **승자가 없어도("선택 없음") 정상 종료다.**
3. `.claude/skills/spec-verify/SKILL.md` 절차(고정 테스트 순서는 `.claude/skills/test-pipeline/SKILL.md`)로 검증하고
   spec.md "검증 기록"을 채운 뒤 `status: Done`, specs/README.md 033 행을 `Done`으로 바꾼다.
4. [REPORT.md](REPORT.md)를 새로 써서 커밋한다(내용은 아래 "보고").
5. `git push origin 033-embedding-bakeoff`.

**하지 않는 것**: 020(Recognizer 구현)·021 시작, main으로 병합·rebase·PR, CoverHunter·MOVE 실행, pyproject.toml·uv.lock 변경,
카탈로그(`data/catalog.csv`)·정답표(`data/spike-017/answers.csv`) 수정. 033이 끝나면 다음 일은 사용자가 정한다.

## 지금 상태 (2026-11-17, 맥에서 인계)

| | |
|---|---|
| 브랜치 | `033-embedding-bakeoff`. 018·019·030·031·032가 쌓인 브랜치라 main보다 훨씬 앞서 있다(아직 main에 병합 안 됨). 그대로 둔다 |
| 끝난 태스크 | T1 `artist_finds`(아티스트 확장은 본인 곡만), T2 카탈로그 재빌드(커버 9곡 제거, 정답표 불변) — 결과는 spec.md "실행 결과" |
| 다음 태스크 | **T3** (정답표 읽기·청크 창) |
| 검증 기준선 | 맥에서 `uv run pytest -q` → `499 passed, 5 deselected`, 백엔드 라인·브랜치 100% |
| 필요 없는 것 | `data/catalog-build/`(iTunes 캐시)는 T2에만 필요했고 이미 끝났다. 이 컴퓨터에 없어도 된다 |

## 읽는 순서

1. 이 파일
2. 저장소 루트 `AGENTS.md`(Codex·일반 LLM) 또는 `CLAUDE.md`(Claude Code) — 프로젝트 규칙. 단 아래 "이 컴퓨터에서 다른 점"이 우선한다.
3. `CONTRIBUTING.md` 3.1(설계·타입 금지 규칙)·5장(TDD·커밋·커버리지)
4. [spec.md](spec.md) → [contract.md](contract.md) → [tasks.md](tasks.md)
5. `.claude/skills/spec-implement/SKILL.md`, `spec-verify/SKILL.md`, `test-pipeline/SKILL.md` — Skill 도구가 없으면 파일을 체크리스트로 읽고 그대로 수행한다.
6. 참고 코드: `scripts/spike_017.py`(yt-dlp 받기·ffmpeg 자르기·청크 캐시·`--report` 패턴), `src/setlister/pipeline/build_catalog_index.py`
   (프리뷰 URL 조회·`download`·`decode_to_wav`·즉시 삭제), `src/setlister/features/chroma.py`(`chroma@0`).

## 이 컴퓨터(GPU)에서 다른 점

AGENTS.md의 맥 전용 내용은 적용하지 않는다: 메인 저장소 경로(`/Users/buschanny/toy/setlister`)와 worktree 설명, `~/.nvm` 경로,
`scripts/codex_spec.sh`·Orca 명령. 그 밖의 규칙(로컬 커밋, 파일 이름으로 스테이징, `--no-verify`·`--amend`·rebase·stash 금지,
테스트는 실제 `data/`를 건드리지 않음, 비밀 출력 금지)은 그대로다.

### 준비

#### Windows GTX 1080 실행 환경 (2026-11-17)

- 실제 인계받은 PC는 Windows 10, **GTX 1080 8GB**다. 위의 1080 Ti 11GB는 기존 가정이다.
  CLEWS는 작은 배치부터 시작하고, VRAM 부족 시 아래 CPU 전환 규칙을 따른다.
- 사용자 승인에 따라 큰 파일은 **`E:\TrackSync\sponge-033`**에 둔다. 가상환경은 그 아래
  `venv`·`venv-gpu`이고, 저장소의 `.venv`·`.venv-gpu`는 NTFS junction으로 연결한다.
  패키지 캐시·임시 파일·모델·오디오·벡터도 E:를 사용한다.
  디스크 중단 기준은 실제 파일을 저장하는 E:의 여유 공간으로 판단한다.
- 프론트엔드 `node_modules`는 C: 저장소 안에 일반 설치하고 pnpm 저장소만 E:에 둔다.
  다른 드라이브의 `node_modules`를 junction으로 연결하면 Turbopack이 파일시스템 루트 밖이라며 거부한다.
  최초 설치 뒤 `pnpm --dir frontend exec next typegen`으로 `LayoutProps` 등 생성 타입을 준비한다.
- Python 3.12.10, Node 22.12.0, 드라이버 582.28, uv 0.9.18로 시작한다. pnpm은
  `frontend/package.json`의 10.30.1을 E:에 설치한다. 프로젝트 의존성 파일은 바꾸지 않는다.
- Windows에서는 `.venv-gpu\Scripts\python.exe`로 실행한다. CUDA용 torch·torchaudio는
  공식 **2.7.1 / cu126** 조합에서 `sm_61` 포함, 행렬곱·합성곱(CPU 결과 대조)·STFT 실행을 확인했다.
  NumPy 2.5.2와 CUDA 텐서 왕복도 확인했다. 기본 검증 venv의 torch 2.15.0과는 분리한다.
- PowerShell 세션마다 `. ./.agent-reports/033-env.ps1`로 E: 캐시 경로와 `PYTHONUTF8=1`을
  적용한다. 이 파일과 설치 로그는 로컬 전용이며, 재현에 필요한 최종 환경은 REPORT.md에도 적는다.

현재 Windows 진행: **T1–T11·최종 검증 완료, 033 Done**. CLEWS DVI best(창 20초·간격 10초),
top-1 45/46·top-5 46/46, 임계값 시작값 0.6362808346748352를 선택했다. 결과는 [REPORT.md](REPORT.md)와
`data/spike-033/results.json`에 있다. 020·021은 시작하지 않는다. T2a·T6a·T6b·T6c는 기존 검증의 Windows 경로·연결 대기·클립보드와
외부 플레이어 픽스처를 정렬한 선행 태스크다. 기본 검증 523 passed·백엔드 라인/브랜치 100%,
Vitest 227 passed·네 지표 100%, 프로덕션 빌드·Playwright 28 passed를 확인했다.
T7은 프리뷰 5곡과 영상 A 챕터 1개로 파일 생성·정규화·임시 WAV 삭제를 확인했다. 전체 측정은 T10에서 한다.
VINet(512차원)·CQTNet(300차원)·CLEWS(1024차원)은 모두 실제 프리뷰로 CUDA 스모크를 통과했다.
CLEWS의 PyTorch 최대 할당/예약은 976.5/1,160MiB였다. 모델별 공식 기본 문맥은 contract.md와 캐시 state.json에 기록했다.
`data/spike-033/{models,vectors,work,cache}`와 `data/spike-017/audio`는 E:의 해당 디렉터리로 연결돼 있다.

```bash
git clone https://github.com/daven-park/TrackSync.git && cd TrackSync
git checkout 033-embedding-bakeoff
# 시스템: Python 3.12, uv, ffmpeg, git. 프론트 검증용 Node 22 + pnpm (pnpm --dir frontend install --frozen-lockfile)
uv sync                     # 테스트·검증용 기본 venv(.venv). 리눅스에서는 pyproject 설정상 CPU torch가 깔린다 — 그대로 둔다
```

### GPU 실행용 venv (`.venv-gpu`, gitignore됨)

`pyproject.toml`의 `[tool.uv.sources]`가 리눅스에서 torch를 CPU 인덱스로 고정하므로, 스파이크 스크립트만 별도 venv에서 CUDA torch로 돈다.
**pyproject·uv.lock은 바꾸지 않는다.**

```bash
uv venv .venv-gpu --python 3.12
uv pip install --python .venv-gpu -e . librosa numpy soundfile httpx yt-dlp
uv pip install --python .venv-gpu torch torchaudio --index-url https://download.pytorch.org/whl/cu126   # Pascal 지원 빌드
.venv-gpu/bin/python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_arch_list())"
```

- GTX 1080 Ti는 Pascal(**sm_61**)이다. `get_arch_list()`에 `sm_61`이 없으면 그 torch 빌드는 이 GPU를 못 쓴다. sm_61을 포함하는
  더 낮은 CUDA 인덱스·버전을 찾아 설치한다. 끝내 안 되면 `--device cpu`로 진행하고 results에 사유를 적는다(멈추지 않는다).
- 모델 저장소가 요구하는 패키지(예: nnAudio, lightning 등)도 `.venv-gpu`에만 넣고 results `extraPackages`에 버전과 함께 적는다.
- 스파이크는 `.venv-gpu/bin/python scripts/spike_033.py …`로 돈다. 테스트·린트·mypy는 기본 venv(`uv run …`)로 돈다.

### 디스크·시간

- 모델 준비 전 `df -h .`: 5GB 미만이면 멈춘다. CLEWS(`clews.zip` 8.7GB, 풀면 더 큼) 준비 전에는 25GB 미만이면 멈춘다.
- 명령 하나가 10분을 넘길 것 같으면 모델별·단계별로 나눠 돈다(스크립트 캐시로 재개). 백그라운드로 돌려 놓고 끝을 기다리는 건 괜찮다.

### 저작권 (NFR-04)

프리뷰는 임베딩 직후 지운다. 영상 오디오(`data/spike-017/audio/`)·청크 wav·벡터 npz·체크포인트(`data/spike-033/` 아래)는
**커밋하지 않는다**. 커밋하는 데이터는 `data/spike-033/results.json`뿐이다. 끝나면 영상 오디오를 지운다(`*.info.json`은 둬도 된다).

## 멈추는 조건 (REPORT.md에 적고 push한 뒤 끝낸다)

- spec-verify가 실패를 두 번 고치고도 통과하지 못한다.
- 디스크 여유가 위 기준 미만이다.
- 스펙 범위를 넘는 변경이 필요하다(예: 채점 방식 자체를 바꿔야 함, 정답표가 틀렸음). 고치지 말고 발견만 적는다.
- 아래는 멈추지 않는다 — spec.md "미결 사항" 규칙대로 기록하고 계속한다: 후보 모델 하나가 돌지 않음, GPU 사용 불가(→ CPU), CLEWS VRAM 부족.

## 커밋

- 메시지는 tasks.md "커밋" 줄 그대로. 마지막 줄은 **작업한 에이전트 자신의** `Co-Authored-By:` 줄
  (Claude: `Co-Authored-By: Claude <noreply@anthropic.com>` 계열, Codex: `Co-Authored-By: Codex <noreply@openai.com>`). 사람이 하면 생략.
- 프론트엔드는 바뀌지 않는다. 그래도 spec-verify의 프론트 단계(lint·typecheck·vitest 100%·build·Playwright)는 돌린다. 3000·8000 포트가 비어 있어야 한다.

## 보고 — `specs/033-embedding-bakeoff/REPORT.md` (커밋)

`.agent-reports/`는 gitignore라 push로 돌아오지 않으므로 보고서는 이 경로에 커밋한다. 한국어로:

1. 태스크별 `T<n> — RED / GREEN / 커밋 해시`
2. 커밋 목록 `git log --oneline 92c68eb..HEAD`
3. 최종 검증 원문 수치 (`N passed`, 백엔드·프론트 커버리지, Playwright 수)
4. 모델별 핵심 수치 표(top-1·top-5·MRR·AUC·임계값·채움 비율·분당 처리 시간·장치)와 `chosen`, 결정 이유
5. 실행 환경: OS, GPU, 드라이버·CUDA, torch 버전, `.venv-gpu` 추가 패키지
6. 내가 내린 결정, 실행 불가 모델과 사유, 범위 밖 발견, 확인 못 한 것, `git status` 깨끗함 확인

마지막으로 터미널에 `DONE 033` 또는 `STOPPED 033: <한 줄 이유>`를 출력한다.
