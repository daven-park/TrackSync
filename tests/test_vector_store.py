import numpy as np
import pytest

from setlister.index.vector_store import VectorStore

pytestmark = pytest.mark.unit


def test_search_on_empty_store_returns_empty_list():
    store = VectorStore(dim=3)

    assert store.search(np.array([1, 0, 0])) == []


def test_add_with_wrong_dimension_raises_value_error():
    store = VectorStore(dim=3)

    with pytest.raises(ValueError, match="expected dim 3"):
        store.add("a", np.array([1, 0]))


def test_add_zero_vector_does_not_divide_by_zero():
    store = VectorStore(dim=2)

    store.add("zero", np.array([0.0, 0.0]))

    results = store.search(np.array([1.0, 0.0]))
    assert results == [("zero", 0.0)]


def test_search_with_zero_query_does_not_divide_by_zero():
    store = VectorStore(dim=2)
    store.add("a", np.array([1.0, 0.0]))

    results = store.search(np.array([0.0, 0.0]))

    assert results == [("a", 0.0)]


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


def test_load_rejects_ids_file_that_is_not_a_string_array(tmp_path):
    store = VectorStore(dim=2)
    store.add("x", np.array([1.0, 0.0]))
    path = tmp_path / "index"
    store.save(path)
    path.with_suffix(".ids.json").write_text("[1, 2]")  # ints, not strings

    with pytest.raises(ValueError, match="JSON array of strings"):
        VectorStore.load(path)


def test_load_rejects_mismatched_ids_and_vectors(tmp_path):
    store = VectorStore(dim=2)
    store.add("x", np.array([1.0, 0.0]))
    path = tmp_path / "index"
    store.save(path)
    path.with_suffix(".ids.json").write_text('["x", "y"]')  # 2 ids, 1 vector

    with pytest.raises(ValueError, match="inconsistent/corrupt"):
        VectorStore.load(path)
