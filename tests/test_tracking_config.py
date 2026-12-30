from __future__ import annotations

import pytest

from setlister.tracking.config import TrackingConfigError, load_tracking_config

pytestmark = pytest.mark.unit

_VALID_ENV = {
    "SETLISTER_TRACKING_URI": "http://mlflow:5000",
    "SETLISTER_TRACKING_SALT": "x" * 32,
}


@pytest.mark.parametrize(
    "environ",
    [
        {},
        {"SETLISTER_TRACKING_URI": ""},
        {
            "SETLISTER_TRACKING_EXPERIMENT": "",
            "SETLISTER_TRACKING_SALT": "short",
            "SETLISTER_TRACKING_TIMEOUT_SECONDS": "abc",
            "SETLISTER_GIT_SHA": "XYZ",
        },
    ],
)
def test_tracking_is_disabled_without_uri(environ: dict[str, str]) -> None:
    assert load_tracking_config(environ) is None


@pytest.mark.parametrize("bundle", [None, "/opt/tracksync/recognition/clews-127"])
def test_catalog_sha256_defaults_to_none(bundle: str | None) -> None:
    environ = _VALID_ENV.copy()
    if bundle is not None:
        environ["SETLISTER_RECOGNITION_BUNDLE"] = bundle
    config = load_tracking_config(environ)
    assert config is not None
    assert config.catalog_sha256 is None


@pytest.mark.parametrize(
    ("overrides", "uri", "experiment", "timeout_seconds", "git_sha"),
    [
        (
            {"SETLISTER_TRACKING_URI": "http://mlflow:5000/"},
            "http://mlflow:5000",
            "TrackSync/service-analysis-dev",
            5.0,
            None,
        ),
        (
            {
                "SETLISTER_TRACKING_URI": "https://mlflow.internal",
                "SETLISTER_TRACKING_EXPERIMENT": "TrackSync/service-x",
                "SETLISTER_TRACKING_TIMEOUT_SECONDS": "30",
                "SETLISTER_GIT_SHA": "abc1234",
            },
            "https://mlflow.internal",
            "TrackSync/service-x",
            30.0,
            "abc1234",
        ),
        (
            {"SETLISTER_TRACKING_URI": "http://127.0.0.1:15000/", "SETLISTER_GIT_SHA": ""},
            "http://127.0.0.1:15000",
            "TrackSync/service-analysis-dev",
            5.0,
            None,
        ),
    ],
)
def test_valid_tracking_config_is_parsed(
    overrides: dict[str, str],
    uri: str,
    experiment: str,
    timeout_seconds: float,
    git_sha: str | None,
) -> None:
    environ = _VALID_ENV | overrides

    config = load_tracking_config(environ)

    assert config is not None
    assert config.uri == uri
    assert config.experiment == experiment
    assert config.salt == b"x" * 32
    assert config.timeout_seconds == timeout_seconds
    assert config.git_sha == git_sha
    assert environ["SETLISTER_TRACKING_SALT"] not in repr(config)


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("SETLISTER_TRACKING_URI", " "),
        ("SETLISTER_TRACKING_URI", "ftp://mlflow:5000"),
        ("SETLISTER_TRACKING_URI", "HTTP://mlflow:5000"),
        ("SETLISTER_TRACKING_URI", "http://"),
        ("SETLISTER_TRACKING_URI", "http://:5000"),
        pytest.param("SETLISTER_TRACKING_URI", "http://user:pw@mlflow:5000", id="uri-with-credentials"),
        ("SETLISTER_TRACKING_URI", "http://@mlflow:5000"),
        ("SETLISTER_TRACKING_URI", "http://mlflow:"),
        ("SETLISTER_TRACKING_URI", "http://mlflow:abc"),
        ("SETLISTER_TRACKING_URI", "http://mlflow:0"),
        ("SETLISTER_TRACKING_URI", "http://mlflow:70000"),
        ("SETLISTER_TRACKING_URI", "http://mlflow:5000/api"),
        ("SETLISTER_TRACKING_URI", "http://mlflow:5000?x=1"),
        ("SETLISTER_TRACKING_URI", "http://mlflow:5000#a"),
        pytest.param("SETLISTER_TRACKING_URI", "http://mlflow:5000?", id="review-uri-empty-query"),
        pytest.param("SETLISTER_TRACKING_URI", "http://mlflow:5000#", id="review-uri-empty-fragment"),
        pytest.param("SETLISTER_TRACKING_URI", "http://ml\x7fflow:5000", id="review-uri-del"),
        ("SETLISTER_TRACKING_URI", "http://mlf low:5000"),
        ("SETLISTER_TRACKING_URI", "http://ml\x01flow:5000"),
        ("SETLISTER_TRACKING_URI", "http://[mlflow"),
        ("SETLISTER_TRACKING_SALT", None),
        pytest.param("SETLISTER_TRACKING_SALT", "x" * 31, id="short-salt"),
        pytest.param("SETLISTER_TRACKING_SALT", "\udcff" * 32, id="salt-not-utf8"),
        ("SETLISTER_TRACKING_EXPERIMENT", "TrackSync/recognition-validation"),
        ("SETLISTER_TRACKING_EXPERIMENT", "TrackSync/service-"),
        ("SETLISTER_TRACKING_EXPERIMENT", " TrackSync/service-x"),
        ("SETLISTER_TRACKING_EXPERIMENT", "TrackSync/service-x "),
        ("SETLISTER_TRACKING_TIMEOUT_SECONDS", "0"),
        ("SETLISTER_TRACKING_TIMEOUT_SECONDS", "-1"),
        ("SETLISTER_TRACKING_TIMEOUT_SECONDS", "30.5"),
        ("SETLISTER_TRACKING_TIMEOUT_SECONDS", "nan"),
        ("SETLISTER_TRACKING_TIMEOUT_SECONDS", "inf"),
        ("SETLISTER_TRACKING_TIMEOUT_SECONDS", "abc"),
        ("SETLISTER_GIT_SHA", "XYZ"),
        ("SETLISTER_GIT_SHA", "abc12"),
        ("SETLISTER_GIT_SHA", "abcdef"),
        ("SETLISTER_GIT_SHA", "a" * 41),
    ],
)
def test_invalid_tracking_config_is_rejected(variable: str, value: str | None) -> None:
    environ = _VALID_ENV.copy()
    if value is None:
        del environ[variable]
    else:
        environ[variable] = value

    with pytest.raises(TrackingConfigError) as caught:
        load_tracking_config(environ)

    message = str(caught.value)
    assert variable in message
    salt = environ.get("SETLISTER_TRACKING_SALT")
    if salt:
        assert salt not in message
    uri = environ["SETLISTER_TRACKING_URI"]
    if uri.strip():
        assert uri not in message
    if not uri.strip() or "\x7f" in uri:
        assert message == "SETLISTER_TRACKING_URI must not contain whitespace or control characters"
    if uri.endswith(("?", "#")):
        assert message == "SETLISTER_TRACKING_URI cannot have a non-root path, query, or fragment"
    assert "\x7f" not in message
    assert "user:pw" not in message
    if variable == "SETLISTER_TRACKING_TIMEOUT_SECONDS":
        assert message == "SETLISTER_TRACKING_TIMEOUT_SECONDS must be finite and in (0, 30]"
    assert caught.value.__cause__ is None
