from pathlib import Path

import pytest

from gcl_transcriber.benchmark import _macro_average, run_benchmark


def test_benchmark_macro_average_ignores_unavailable_metrics():
    result = _macro_average([
        {"precision": 0.8, "f1": 0.7, "duration_mae_seconds": None},
        {"precision": 1.0, "f1": 0.9, "duration_mae_seconds": 0.2},
    ])

    assert result["precision"] == pytest.approx(0.9)
    assert result["f1"] == pytest.approx(0.8)
    assert result["duration_mae_seconds"] == pytest.approx(0.2)


def test_benchmark_requires_nonempty_manifest(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"cases": []}', encoding="utf-8")

    with pytest.raises(ValueError, match="non-empty"):
        run_benchmark(
            manifest,
            tmp_path / "output",
            backends=["ensemble"],
        )
