import pytest

from setlister.pipeline.evaluate import evaluate, main

pytestmark = pytest.mark.unit


def test_main_prints_accuracy_report(capsys):
    main()

    output = capsys.readouterr().out
    assert "Top-1 accuracy" in output
    assert "Top-5 accuracy" in output


def test_synthetic_retrieval_recovers_song_id_with_high_accuracy():
    result = evaluate(n_songs=20, covers_per_song=4, noise_std=0.15, seed=0)

    assert result.n_queries == 80
    assert result.top1_accuracy > 0.8
    assert result.top5_accuracy > 0.95


def test_higher_noise_degrades_accuracy():
    low_noise = evaluate(n_songs=20, covers_per_song=4, noise_std=0.05, seed=0)
    high_noise = evaluate(n_songs=20, covers_per_song=4, noise_std=0.8, seed=0)

    assert low_noise.top1_accuracy >= high_noise.top1_accuracy
