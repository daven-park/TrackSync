#!/usr/bin/env bash
set -euo pipefail
grep -Fq 'yt-dlp-ejs==0.9.0' deploy/backend.Dockerfile
grep -Fq 'bgutil-ytdlp-pot-provider==2.0.2 --hash=sha256:4f488008d25a715837df79472aad06ea052d20e14ad3a02609bbb0fbd746b8be' deploy/backend.Dockerfile
grep -Fq -- '--js-runtimes node' deploy/backend.Dockerfile
grep -Fq '/usr/local/bin/node' deploy/backend.Dockerfile
python3 - <<'PY'
from subprocess import CompletedProcess, TimeoutExpired
from unittest.mock import patch
from deploy.probe_youtube import probe
for error, category in [(b"Sign in to confirm", "access"), (b"HTTP Error 429", "rate"), (b"no supported JavaScript runtime", "runtime"), (b"Requested format is not available", "format"), (b"video is unavailable", "unavailable"),(b"private text", "unknown")]:
    with patch("subprocess.run",return_value=CompletedProcess([],1,b"",error)) as run:
        assert probe("BaW_jenozKc")==category
        assert run.call_args.kwargs["timeout"]==30
        assert "--dump-json" in run.call_args.args[0]
with patch("subprocess.run",side_effect=TimeoutExpired("yt-dlp",30)):
    assert probe("BaW_jenozKc")=="timeout"
with patch("subprocess.run",return_value=CompletedProcess([],0,b"{}",b"")):
    assert probe("BaW_jenozKc")=="ok"
with patch("subprocess.run") as run:
    assert probe("--help")=="invalid"
    run.assert_not_called()
PY
