"""e2e: an upload job runs to `done` with real ffmpeg and a real process pool (specs/002 AC-6)."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf
from sqlalchemy.orm import sessionmaker

from setlister.api.database import Base, make_engine
from setlister.api.models import ChunkRecord, SourceRecord, UserRecord
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.pipeline import process_upload_job

pytestmark = pytest.mark.e2e


def test_upload_job_reaches_done_with_real_ffmpeg_and_process_pool(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", tmp_path / "sources")

    sr = 22050
    t = np.linspace(0, 70.0, int(sr * 70.0), endpoint=False)
    audio_path = tmp_path / "upload.wav"
    sf.write(audio_path, np.sin(2 * np.pi * 440.0 * t), sr)

    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        user = UserRecord(google_sub="sub-e2e", email="e2e@example.com")
        session.add(user)
        session.commit()
        source = SourceRecord(user_id=user.id, status="queued")
        session.add(source)
        session.commit()

        process_upload_job(session, source.id, audio_path)

        assert session.get(SourceRecord, source.id).status == "done"
        chunks = session.query(ChunkRecord).filter_by(source_id=source.id).all()
        assert chunks
        assert all(chunk.status == "done" for chunk in chunks)
