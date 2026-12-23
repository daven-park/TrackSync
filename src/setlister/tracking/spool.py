import hashlib
import json
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, ValidationError

from setlister.tracking.artifacts import (
    ARTIFACT_SCHEMA_VERSION,
    ArtifactBundle,
    ArtifactFacts,
    ArtifactFile,
    build_artifact_bundle,
    check_artifact_privacy,
)
from setlister.tracking.outbox import (
    ARTIFACT_SPOOL_MAX_BYTES,
    ArtifactSpool,
    RunOpening,
    SpooledArtifacts,
    TerminalEvent,
    TrackingOutbox,
)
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


class SpoolStatus(StrEnum):
    READY = "ready"
    ABSENT = "absent"
    UNSUPPORTED_VERSION = "unsupported_version"
    CORRUPT = "corrupt"


class SpoolRead(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    status: SpoolStatus
    bundle: ArtifactBundle | None


def decode_artifact_facts(spooled: SpooledArtifacts, *, analysis_key: str) -> ArtifactFacts:
    if spooled.artifact_schema_version != ARTIFACT_SCHEMA_VERSION:
        raise ArtifactSpoolVersionError("unsupported artifact spool version")
    if (
        not spooled.body.isascii()
        or hashlib.sha256(spooled.body.encode("ascii")).hexdigest() != spooled.sha256
    ):
        raise ArtifactSpoolError("artifact spool checksum mismatch")
    try:
        facts = ArtifactFacts.model_validate_json(spooled.body)
    except ValidationError:
        raise ArtifactSpoolError("artifact spool body is invalid") from None
    if facts.analysis_key != analysis_key:
        raise ArtifactSpoolError("artifact spool key does not match")
    return facts


def load_artifact_bundle(outbox: TrackingOutbox, analysis_key: str) -> SpoolRead:
    spooled = outbox.artifact_spool(analysis_key)
    if spooled is None:
        return SpoolRead(status=SpoolStatus.ABSENT, bundle=None)
    try:
        facts = decode_artifact_facts(spooled, analysis_key=analysis_key)
    except ArtifactSpoolVersionError:
        return SpoolRead(status=SpoolStatus.UNSUPPORTED_VERSION, bundle=None)
    except ArtifactSpoolError:
        return SpoolRead(status=SpoolStatus.CORRUPT, bundle=None)
    return SpoolRead(status=SpoolStatus.READY, bundle=build_artifact_bundle(facts))
