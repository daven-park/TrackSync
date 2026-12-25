import ast
import hashlib
import json
from pathlib import Path

import pytest
from tracking_spool_fixtures import (
    backfill_artifacts,
    live_full_artifacts,
    max_size_artifacts,
    opening_and_terminal,
    upload_failed_artifacts,
)

from setlister.tracking import spool
from setlister.tracking.artifacts import ArtifactFacts, ArtifactFile, ArtifactPrivacyError
from setlister.tracking.outbox import ARTIFACT_SPOOL_MAX_BYTES, Outcome, RunKind, SpooledArtifacts
from setlister.tracking.spool import SPOOL_PRIVACY_PATH, ArtifactSpoolError, encode_artifact_facts

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_encode_artifact_facts_is_canonical_ascii(facts: ArtifactFacts) -> None:
    opening, terminal = opening_and_terminal(facts)
    document = encode_artifact_facts(facts, opening=opening, terminal=terminal)
    assert document.artifact_schema_version == "1"
    assert document.body == json.dumps(
        facts.model_dump(mode="json"),
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    assert document.body.isascii()
    assert "\n" not in document.body and " " not in document.body
    assert document == encode_artifact_facts(facts, opening=opening, terminal=terminal)
    assert ArtifactFacts.model_validate_json(document.body) == facts


@pytest.mark.parametrize("field", ["analysis_key", "run_kind", "tags", "outcome", "end_time_ms", "record"])
def test_encode_rejects_facts_that_do_not_match_the_terminal(field: str) -> None:
    facts = live_full_artifacts()
    opening, terminal = opening_and_terminal(facts)
    match field:
        case "analysis_key":
            opening = opening.model_copy(update={field: "f" * 32})
        case "run_kind":
            opening = opening.model_copy(update={field: RunKind.BACKFILL})
        case "tags":
            opening.tags[next(iter(opening.tags))] = "changed"
        case "outcome":
            terminal = terminal.model_copy(update={field: Outcome.FAILED})
        case "end_time_ms":
            terminal = terminal.model_copy(update={field: terminal.end_time_ms + 1})
        case "record":
            metric = terminal.record.metrics[0]
            terminal.record.metrics[0] = metric.model_copy(update={"value": metric.value + 1})
    with pytest.raises(ArtifactSpoolError) as exc:
        encode_artifact_facts(facts, opening=opening, terminal=terminal)
    assert str(exc.value) == "artifact facts do not match the terminal record"


def test_encode_runs_the_artifact_privacy_check(monkeypatch: pytest.MonkeyPatch) -> None:
    facts = live_full_artifacts()
    opening, terminal = opening_and_terminal(facts)
    calls: list[tuple[ArtifactFile, ...]] = []

    def check(files: tuple[ArtifactFile, ...]) -> None:
        calls.append(files)
        if len(calls) > 1:
            raise ArtifactPrivacyError("artifact contains a url")

    monkeypatch.setattr("setlister.tracking.spool.check_artifact_privacy", check)
    document = encode_artifact_facts(facts, opening=opening, terminal=terminal)
    [(file,)] = calls
    assert file.path == SPOOL_PRIVACY_PATH == "artifact_facts.json"
    assert file.content_type == "application/json"
    assert file.data == document.body.encode("ascii")
    assert file.sha256 == hashlib.sha256(file.data).hexdigest()
    with pytest.raises(ArtifactPrivacyError, match="^artifact contains a url$"):
        encode_artifact_facts(facts, opening=opening, terminal=terminal)


def test_encode_enforces_the_size_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    maximum = max_size_artifacts()
    opening, terminal = opening_and_terminal(maximum)
    assert (
        len(encode_artifact_facts(maximum, opening=opening, terminal=terminal).body)
        <= ARTIFACT_SPOOL_MAX_BYTES
    )
    facts = live_full_artifacts()
    opening, terminal = opening_and_terminal(facts)
    document = encode_artifact_facts(facts, opening=opening, terminal=terminal)
    limit = "setlister.tracking.spool.ARTIFACT_SPOOL_MAX_BYTES"
    monkeypatch.setattr(limit, len(document.body) - 1)
    with pytest.raises(ArtifactSpoolError) as exc:
        encode_artifact_facts(facts, opening=opening, terminal=terminal)
    assert str(exc.value) == "artifact facts exceed the spool size limit"
    monkeypatch.setattr(limit, len(document.body))
    assert encode_artifact_facts(facts, opening=opening, terminal=terminal) == document


def test_spool_module_imports_only_allowed_modules() -> None:
    allowed = {
        "setlister.tracking.artifacts": {
            "ARTIFACT_SCHEMA_VERSION",
            "ArtifactBundle",
            "ArtifactFacts",
            "ArtifactFile",
            "build_artifact_bundle",
            "check_artifact_privacy",
        },
        "setlister.tracking.payload": {"build_run_payload"},
        "setlister.tracking.outbox": {
            "ARTIFACT_SPOOL_MAX_BYTES",
            "ArtifactSpool",
            "RunOpening",
            "SpooledArtifacts",
            "TerminalEvent",
            "TrackingOutbox",
        },
    }
    for node in ast.walk(ast.parse(Path(spool.__file__).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            assert all(alias.name.split(".")[0] != "setlister" for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            if node.module and node.module.split(".")[0] == "setlister":
                assert node.module in allowed
                assert {alias.name for alias in node.names} <= allowed[node.module]


def test_decode_artifact_facts_rules() -> None:
    facts = live_full_artifacts()
    opening, terminal = opening_and_terminal(facts)
    doc = encode_artifact_facts(facts, opening=opening, terminal=terminal)

    def stored(body: str) -> SpooledArtifacts:
        return SpooledArtifacts(
            artifact_schema_version=doc.artifact_schema_version,
            body=body,
            sha256=hashlib.sha256(body.encode("ascii")).hexdigest(),
            size_bytes=len(body),
            created_ms=1,
        )

    row = stored(doc.body)
    key = facts.analysis_key
    assert spool.decode_artifact_facts(row, analysis_key=key) == facts
    bad_hash = ("0" if row.sha256[0] != "0" else "1") + row.sha256[1:]
    damaged = row.model_copy(update={"sha256": bad_hash})
    for source in (row, damaged):
        future = source.model_copy(update={"artifact_schema_version": "2"})
        with pytest.raises(
            spool.ArtifactSpoolVersionError, match="^unsupported artifact spool version$"
        ) as version:
            spool.decode_artifact_facts(future, analysis_key=key)
        assert isinstance(version.value, ArtifactSpoolError)
    for invalid in (
        damaged,
        row.model_copy(update={"body": "\u2603"}),
        damaged.model_copy(update={"body": "{}"}),
    ):
        with pytest.raises(ArtifactSpoolError, match="^artifact spool checksum mismatch$"):
            spool.decode_artifact_facts(invalid, analysis_key=key)
    for body in ("{}", "[1]"):
        with pytest.raises(ArtifactSpoolError, match="^artifact spool body is invalid$") as exc:
            spool.decode_artifact_facts(stored(body), analysis_key=key)
        assert "input" not in str(exc.value)
        assert "validation error" not in str(exc.value)
        assert exc.value.__suppress_context__
    with pytest.raises(ArtifactSpoolError, match="^artifact spool key does not match$"):
        spool.decode_artifact_facts(row, analysis_key=upload_failed_artifacts().analysis_key)
