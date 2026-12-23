import hashlib
import json

from setlister.tracking.artifacts import (
    ARTIFACT_SCHEMA_VERSION,
    ArtifactFacts,
    ArtifactFile,
    check_artifact_privacy,
)
from setlister.tracking.outbox import ARTIFACT_SPOOL_MAX_BYTES, ArtifactSpool, RunOpening, TerminalEvent
from setlister.tracking.payload import build_run_payload

SPOOL_PRIVACY_PATH = "artifact_facts.json"


class ArtifactSpoolError(ValueError): ...


class ArtifactSpoolVersionError(ArtifactSpoolError): ...


def encode_artifact_facts(
    facts: ArtifactFacts, *, opening: RunOpening, terminal: TerminalEvent
) -> ArtifactSpool:
    payload = build_run_payload(facts.analysis)
    if (
        facts.analysis_key != opening.analysis_key
        or facts.analysis.context.run_kind != opening.run_kind
        or payload.opening_tags != opening.tags
        or payload.outcome != terminal.outcome
        or payload.end_time_ms != terminal.end_time_ms
        or payload.record != terminal.record
    ):
        raise ArtifactSpoolError("artifact facts do not match the terminal record")

    body = json.dumps(
        facts.model_dump(mode="json"),
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    if len(body) > ARTIFACT_SPOOL_MAX_BYTES:
        raise ArtifactSpoolError("artifact facts exceed the spool size limit")

    data = body.encode("ascii")
    file = ArtifactFile(
        path=SPOOL_PRIVACY_PATH,
        content_type="application/json",
        data=data,
        sha256=hashlib.sha256(data).hexdigest(),
    )
    check_artifact_privacy((file,))
    return ArtifactSpool(artifact_schema_version=ARTIFACT_SCHEMA_VERSION, body=body)
