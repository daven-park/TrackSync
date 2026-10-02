from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from setlister.api.database import Base, get_db, make_engine
from setlister.api.main import app
from setlister.api.models import SongRecord

pytestmark = pytest.mark.integration


@pytest.fixture
def client() -> Generator[TestClient]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    testing_session_local = sessionmaker(bind=engine)

    def override_get_db() -> Generator[Session]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with testing_session_local() as session:
        session.add(SongRecord(song_id="s001", title="Test Song", artist="Test Artist"))
        session.commit()

    yield TestClient(app)

    app.dependency_overrides.clear()


def test_list_songs_returns_seeded_song(client: TestClient) -> None:
    response = client.get("/songs")

    assert response.status_code == 200
    assert response.json() == [{"song_id": "s001", "title": "Test Song", "artist": "Test Artist"}]


def test_get_song_by_id_returns_that_song(client: TestClient) -> None:
    response = client.get("/songs/s001")

    assert response.status_code == 200
    assert response.json()["title"] == "Test Song"


def test_get_missing_song_returns_404(client: TestClient) -> None:
    response = client.get("/songs/does-not-exist")

    assert response.status_code == 404
