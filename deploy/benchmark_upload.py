"""Run against a disposable local API. Requires FFmpeg and the installed PANNs checkpoint."""

import argparse
import json
import math
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

VIDEO = "https://www.youtube.com/watch?v=testStream1"


def tree_rss(pid: int) -> int:
    """Sum RSS in KiB, including shared pages counted by each process."""
    output = subprocess.check_output(["ps", "-axo", "pid=,ppid=,rss="], text=True)
    rows = [tuple(map(int, line.split())) for line in output.splitlines()]
    members = {pid}
    while more := {child for child, parent, _ in rows if parent in members} - members:
        members.update(more)
    return sum(size for child, _, size in rows if child in members)


def data_bytes(root: Path) -> int:
    total = 0
    for path in root.rglob("*"):
        try:
            if path.is_file():
                total += path.stat().st_size
        except FileNotFoundError:
            continue
    return total


def measure(client: httpx.Client, pid: int, root: Path, audio: Path, jobs: int) -> dict[str, float]:
    def submit(_: int) -> int:
        with audio.open("rb") as f:
            response = client.post(
                "/jobs/video", files={"file": (audio.name, f, "audio/mp4")}, data={"youtubeUrl": VIDEO}
            )
        return int(response.raise_for_status().json()["jobId"])

    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        ids = set(pool.map(submit, range(jobs)))
    latencies = []
    peak_rss = peak_disk = 0
    queued = False
    pending = ids.copy()
    while pending:
        if time.monotonic() - start > 420:
            raise TimeoutError("analysis did not complete")
        peak_rss = max(peak_rss, tree_rss(pid))
        peak_disk = max(peak_disk, data_bytes(root))
        for job in list(pending):
            before = time.monotonic()
            status = client.get(f"/jobs/{job}").raise_for_status().json()["status"]
            latencies.append((time.monotonic() - before) * 1000)
            queued |= status == "queued"
            if status in {"failed", "partial"}:
                raise RuntimeError(f"job {job}: {status}")
            if status == "done" and not (root / str(job)).exists():
                pending.remove(job)
        if pending:
            time.sleep(0.5)
    elapsed = time.monotonic() - start
    duration = 0.0
    for job in ids:
        timeline = client.get(f"/timeline/{job}").raise_for_status().json()
        duration += float(timeline["durationSeconds"])
        if timeline["sourceUrl"] != VIDEO or not timeline["durationSeconds"]:
            raise RuntimeError("missing playback reference or duration")
    if len(ids) != jobs:
        raise RuntimeError("duplicate job")
    return {
        "completed": len(ids),
        "queued_observed": queued,
        "audio_seconds": round(duration, 1),
        "seconds": round(elapsed, 2),
        "rss_mib": round(peak_rss / 1024, 1),
        "data_mib": round(peak_disk / 1024**2, 2),
        "samples": len(latencies),
        "status_p95_ms": round(sorted(latencies)[math.ceil(len(latencies) * 0.95) - 1], 2),
    }


def run(folder: Path, seconds: int, jobs: int, source: Path | None) -> dict[str, float]:
    root = folder / "sources"
    os.environ.update(
        SETLISTER_DATABASE_URL=f"sqlite:///{folder}/test.db",
        SETLISTER_DATA_ROOT=str(root),
        SETLISTER_JWT_SECRET=secrets.token_hex(32),
        SETLISTER_SEGMENT_CLASSIFIER="panns",
        OMP_NUM_THREADS="2",
        MKL_NUM_THREADS="2",
        OPENBLAS_NUM_THREADS="1",
    )
    from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
    from setlister.db.database import Base, SessionLocal, engine
    from setlister.db.models import UserRecord

    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        user = UserRecord(google_sub="benchmark", email="benchmark@example.test")
        session.add(user)
        session.commit()
        token = issue_session_token(user.id)
    engine.dispose()
    audio = folder / "show.m4a"
    inputs = (
        ["-f", "lavfi", "-i", f"sine=duration={seconds}"]
        if source is None
        else [
            "-stream_loop",
            "-1",
            "-protocol_whitelist",
            "file",
            "-i",
            str(source.resolve(strict=True)),
            "-map",
            "0:a:0",
            "-t",
            str(seconds),
        ]
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            *inputs,
            "-ac",
            "1",
            "-ar",
            "32000",
            "-b:a",
            "96k",
            str(audio),
        ],
        check=True,
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "setlister.api.main:app",
                "--fd",
                str(sock.fileno()),
                "--no-access-log",
            ],
            pass_fds=(sock.fileno(),),
            stdout=sys.stderr,
        )
        sock.close()
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}",
                cookies={SESSION_COOKIE_NAME: token},
                trust_env=False,
                timeout=30,
            ) as client:
                for _ in range(100):
                    try:
                        client.get("/health").raise_for_status()
                        break
                    except httpx.ConnectError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("server not ready")
                return measure(client, server.pid, root, audio, jobs)
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=660)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--jobs", type=int, choices=[1, 2, 3], default=1)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 3600:
        parser.error("expected 1 to 3600 seconds")
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(run(Path(folder), args.seconds, args.jobs, args.input)))
