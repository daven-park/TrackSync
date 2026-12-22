"""Integration tests for tracking lifecycle paths."""

import shutil
from pathlib import Path

import pytest

from setlister.tracking.lifecycle import TrackingLifecycleError, resolve_outbox_path

pytestmark = pytest.mark.integration

_OUTSIDE = "tracking outbox path must be outside the audio data root"


@pytest.mark.parametrize("environ", [{}, {"SETLISTER_TRACKING_OUTBOX_PATH": ""}])
def test_default_outbox_path_sits_beside_the_audio_root(tmp_path: Path, environ: dict[str, str]) -> None:
    root = tmp_path / "data" / "sources"
    root.parent.mkdir()
    expected = tmp_path / "data" / "tracking" / "outbox.db"
    explicit = tmp_path / "elsewhere" / "o.db"
    assert resolve_outbox_path({"SETLISTER_TRACKING_OUTBOX_PATH": str(explicit)}, data_root=root) == explicit
    assert not explicit.parent.exists()
    assert not expected.parent.exists()

    outbox = resolve_outbox_path(environ, data_root=root)
    assert outbox == expected
    assert outbox.is_absolute()
    assert outbox.parent.is_dir()
    assert resolve_outbox_path(environ, data_root=root) == outbox

    outbox.touch()
    source = root / "1"
    source.mkdir(parents=True)
    (source / "a.wav").touch()
    shutil.rmtree(source)
    assert outbox.is_file()


@pytest.mark.parametrize(
    ("location", "message"),
    [
        ("relative", "tracking outbox path must be absolute"),
        ("nested", _OUTSIDE),
        ("same", _OUTSIDE),
        ("normalized", _OUTSIDE),
        ("filesystem", _OUTSIDE),
        ("missing", "tracking outbox directory could not be created"),
    ],
)
def test_outbox_path_rejects_relative_or_audio_locations(tmp_path: Path, location: str, message: str) -> None:
    root = tmp_path / "data" / "sources"
    paths = {
        "relative": Path("outbox.db"),
        "nested": root / "x" / "o.db",
        "same": root,
        "normalized": root / ".." / "sources" / "o.db",
    }
    if location == "filesystem":
        root = Path(tmp_path.anchor)
    elif location == "missing":
        root = tmp_path / "missing" / "sources"
    environ = {"SETLISTER_TRACKING_OUTBOX_PATH": str(paths[location])} if location in paths else {}

    with pytest.raises(TrackingLifecycleError) as caught:
        resolve_outbox_path(environ, data_root=root)
    assert str(caught.value) == message
    assert str(tmp_path) not in str(caught.value)
    assert caught.value.__cause__ is None


def test_default_outbox_path_rejects_a_link_into_the_audio_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_root = tmp_path / "data" / "sources"
    data_root.mkdir(parents=True)
    default = tmp_path.resolve() / "data" / "tracking" / "outbox.db"
    original = Path.resolve
    called = False

    def fake(self: Path, strict: bool = False) -> Path:
        nonlocal called
        if self == default:
            called = True
            return original(data_root) / "captured" / "outbox.db"
        return original(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", fake)
    with pytest.raises(TrackingLifecycleError) as caught:
        resolve_outbox_path({}, data_root=data_root)
    assert called
    assert str(caught.value) == _OUTSIDE
    assert str(tmp_path) not in str(caught.value)
    assert caught.value.__cause__ is None
