"""Parse the environment settings for service analysis tracking."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit


class TrackingConfigError(ValueError):
    """An enabled tracking configuration does not satisfy its contract."""


@dataclass(frozen=True)
class TrackingConfig:
    uri: str
    experiment: str
    salt: bytes = field(repr=False)
    timeout_seconds: float
    git_sha: str | None
    catalog_sha256: str | None = None


def _normalize_uri(uri: str) -> str:
    if any(character.isspace() or ord(character) < 0x20 or ord(character) == 0x7F for character in uri):
        raise TrackingConfigError("SETLISTER_TRACKING_URI must not contain whitespace or control characters")
    if not uri.startswith(("http://", "https://")):
        raise TrackingConfigError("SETLISTER_TRACKING_URI must start with http:// or https://")

    try:
        parts = urlsplit(uri)
    except ValueError:
        raise TrackingConfigError("SETLISTER_TRACKING_URI must have a valid host") from None
    if not parts.hostname:
        raise TrackingConfigError("SETLISTER_TRACKING_URI must have a host")
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise TrackingConfigError("SETLISTER_TRACKING_URI must not contain credentials")

    port_error = "SETLISTER_TRACKING_URI port must be in [1, 65535] when specified"
    if parts.netloc.endswith(":"):
        raise TrackingConfigError(port_error)
    try:
        port = parts.port
    except ValueError:
        raise TrackingConfigError(port_error) from None
    if port is not None and not 1 <= port <= 65535:
        raise TrackingConfigError(port_error)

    if parts.path not in ("", "/") or "?" in uri or "#" in uri:
        raise TrackingConfigError("SETLISTER_TRACKING_URI cannot have a non-root path, query, or fragment")
    return uri.removesuffix("/")


def load_tracking_config(environ: Mapping[str, str]) -> TrackingConfig | None:
    uri = environ.get("SETLISTER_TRACKING_URI")
    if not uri:
        return None
    uri = _normalize_uri(uri)

    experiment = environ.get("SETLISTER_TRACKING_EXPERIMENT", "TrackSync/service-analysis-dev")
    prefix = "TrackSync/service-"
    if experiment != experiment.strip() or not experiment.startswith(prefix) or experiment == prefix:
        raise TrackingConfigError(
            "SETLISTER_TRACKING_EXPERIMENT must start with TrackSync/service-, have a suffix, "
            "and have no surrounding whitespace"
        )

    try:
        salt = environ.get("SETLISTER_TRACKING_SALT", "").encode("utf-8")
    except UnicodeEncodeError:
        raise TrackingConfigError("SETLISTER_TRACKING_SALT must be valid UTF-8") from None
    if len(salt) < 32:
        raise TrackingConfigError("SETLISTER_TRACKING_SALT must be at least 32 UTF-8 bytes")

    timeout_error = "SETLISTER_TRACKING_TIMEOUT_SECONDS must be finite and in (0, 30]"
    try:
        timeout_seconds = float(environ.get("SETLISTER_TRACKING_TIMEOUT_SECONDS", "5.0"))
    except ValueError:
        raise TrackingConfigError(timeout_error) from None
    if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 30:
        raise TrackingConfigError(timeout_error)

    git_sha = environ.get("SETLISTER_GIT_SHA") or None
    if git_sha is not None and not re.fullmatch(r"[0-9a-f]{7,40}", git_sha):
        raise TrackingConfigError("SETLISTER_GIT_SHA must be 7 to 40 lowercase hexadecimal characters")

    return TrackingConfig(uri, experiment, salt, timeout_seconds, git_sha)
