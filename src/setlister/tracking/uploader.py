from setlister.tracking.outbox import StopReason, TrackingOutbox
from setlister.tracking.rest import MlflowRestClient, MlflowRun
from setlister.tracking.sender import ArtifactsUnavailableError, LeaseRenewal
from setlister.tracking.spool import SpoolStatus, load_artifact_bundle

MANIFEST_PATH = "manifest.json"


class SpoolArtifactUploader:
    def __init__(self, outbox: TrackingOutbox, client: MlflowRestClient) -> None:
        self._outbox = outbox
        self._client = client

    def __call__(self, analysis_key: str, run: MlflowRun, renew: LeaseRenewal) -> None:
        read = load_artifact_bundle(self._outbox, analysis_key)
        if read.status == SpoolStatus.ABSENT:
            raise ArtifactsUnavailableError(StopReason.ARTIFACTS_ABSENT)
        if read.status == SpoolStatus.UNSUPPORTED_VERSION:
            raise ArtifactsUnavailableError(StopReason.ARTIFACTS_UNSUPPORTED_VERSION)
        if read.status == SpoolStatus.CORRUPT:
            raise ArtifactsUnavailableError(StopReason.ARTIFACTS_CORRUPT)

        assert read.bundle is not None
        files = sorted(read.bundle.files, key=lambda f: f.path == MANIFEST_PATH)
        for f in files:
            renew()
            self._client.upload_artifact(run, f.path, f.data)
