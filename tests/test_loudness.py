import subprocess
from pathlib import Path
from unittest.mock import call, patch

import pytest

from setlister.ingest.loudness import RMS_FILTER, SILENCE_DBFS, loudness_per_second, stitch_loudness

pytestmark = pytest.mark.unit


def test_loudness_per_second_reads_ffmpeg_rms() -> None:
    path = Path("chunk.wav")
    stdout = "\n".join(
        f"frame:{i} pts:{i * 22050} pts_time:{i}\nlavfi.astats.Overall.RMS_level={value}"
        for i, value in enumerate(["-inf", "-inf", "-9.03", "-9.03"])
    )
    result = subprocess.CompletedProcess[str]([], 0, stdout=stdout, stderr="")
    with patch("subprocess.run", return_value=result) as run:
        assert loudness_per_second(path, 0, 4) == [0, 0, 85, 85]
        assert loudness_per_second(path, 2.9, 3) == [85, 85, 0]
        assert loudness_per_second(path, 10, 2) == [0, 0]
        assert loudness_per_second(path, 0, 0) == []
        run.assert_called_with(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", RMS_FILTER, "-f", "null", "-"],
            capture_output=True,
            text=True,
            check=False,
        )
    assert SILENCE_DBFS == -60.0
    assert RMS_FILTER == (
        "asetnsamples=n=22050:p=0,astats=metadata=1:reset=1,"
        "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-"
    )

    edges = "\n".join(f"lavfi.astats.Overall.RMS_level={value}" for value in ["nan", "-100", "6"])
    with patch("subprocess.run", return_value=subprocess.CompletedProcess[str]([], 0, edges, "")):
        assert loudness_per_second(path, 0, 3) == [0, 0, 100]
    with (
        patch("subprocess.run", return_value=subprocess.CompletedProcess[str]([], 1, "", "bad audio")),
        pytest.raises(RuntimeError, match="bad audio"),
    ):
        loudness_per_second(path, 0, 1)


def test_stitch_loudness_gives_the_overlap_to_the_next_chunk() -> None:
    first, second = Path("first.wav"), Path("second.wav")

    def loudness(path: Path, offset_seconds: float, count: int) -> list[int]:
        return [10 if path == first else 20] * count

    with patch("setlister.ingest.loudness.loudness_per_second", side_effect=loudness) as read:
        values = stitch_loudness([(first, 0.0, 615.0), (second, 600.0, 1215.0)])
        assert len(values) == 1215
        assert values == [10] * 600 + [20] * 615
        assert values[600:615] == [20] * 15
        assert read.call_args_list == [call(first, 0, 600), call(second, 0, 615)]
        assert stitch_loudness([(first, 0.0, 2.5)]) == [10] * 3
        assert stitch_loudness([]) == []
