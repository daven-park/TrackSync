"""Resolve storage paths for tracking."""

from collections.abc import Mapping
from pathlib import Path

OUTBOX_PATH_ENV = "SETLISTER_TRACKING_OUTBOX_PATH"
DEFAULT_OUTBOX_DIRNAME = "tracking"
DEFAULT_OUTBOX_FILENAME = "outbox.db"


class TrackingLifecycleError(Exception):
    """Tracking storage could not be configured safely."""


def resolve_outbox_path(environ: Mapping[str, str], *, data_root: Path) -> Path:
    root = data_root.resolve()
    configured = environ.get(OUTBOX_PATH_ENV)
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            raise TrackingLifecycleError("tracking outbox path must be absolute") from None
    else:
        path = root.parent / DEFAULT_OUTBOX_DIRNAME / DEFAULT_OUTBOX_FILENAME
        if path.is_relative_to(root):
            raise TrackingLifecycleError("tracking outbox path must be outside the audio data root") from None
        try:
            path.parent.mkdir(exist_ok=True)
        except OSError:
            raise TrackingLifecycleError("tracking outbox directory could not be created") from None

    resolved = path.resolve()
    if resolved.is_relative_to(root):
        raise TrackingLifecycleError("tracking outbox path must be outside the audio data root") from None
    return resolved
