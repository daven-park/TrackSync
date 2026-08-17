import numpy as np

from setlister.index.vector_store import VectorStore


def test_add_and_search_returns_nearest_first():
    store = VectorStore(dim=4)
    store.add("a", np.array([1, 0, 0, 0]))
    store.add("b", np.array([0, 1, 0, 0]))
    store.add("c", np.array([0.9, 0.1, 0, 0]))

    results = store.search(np.array([1, 0, 0, 0]), k=2)
    ids = [vector_id for vector_id, _ in results]

    assert ids[0] == "a"
    assert "c" in ids
    assert "b" not in ids


def test_search_excludes_ids():
    store = VectorStore(dim=2)
    store.add("a", np.array([1, 0]))
    store.add("b", np.array([0.99, 0.01]))

    results = store.search(np.array([1, 0]), k=2, exclude_ids={"a"})

    assert [vector_id for vector_id, _ in results] == ["b"]


def test_save_and_load_round_trip(tmp_path):
    store = VectorStore(dim=3)
    store.add("x", np.array([1, 2, 3]))

    path = tmp_path / "index"
    store.save(path)
    loaded = VectorStore.load(path)

    assert len(loaded) == 1
    results = loaded.search(np.array([1, 2, 3]), k=1)
    assert results[0][0] == "x"
