import json

import pytest

from gcl_transcriber.fusion_calibration import (
    DEFAULT_FUSION_WEIGHTS,
    derive_fusion_weights,
    load_fusion_weights,
)


def test_reference_scores_produce_bounded_weights():
    weights = derive_fusion_weights({
        "yourmt3": 0.9,
        "basic_pitch": 0.6,
        "transkun": 0.75,
    })

    assert set(weights) == set(DEFAULT_FUSION_WEIGHTS)
    assert all(0.25 <= weight <= 2.0 for weight in weights.values())
    assert weights["yourmt3"] > DEFAULT_FUSION_WEIGHTS["yourmt3"]
    assert weights["basic_pitch"] < DEFAULT_FUSION_WEIGHTS["basic_pitch"]


def test_calibration_loader_uses_defaults_for_missing_or_invalid_file(tmp_path):
    missing = tmp_path / "missing.json"
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{not json", encoding="utf-8")

    assert load_fusion_weights(missing) == DEFAULT_FUSION_WEIGHTS
    assert load_fusion_weights(invalid) == DEFAULT_FUSION_WEIGHTS


def test_calibration_loader_accepts_only_bounded_known_weights(tmp_path):
    path = tmp_path / "weights.json"
    path.write_text(json.dumps({
        "weights": {
            "yourmt3": 1.2,
            "basic_pitch": 0.4,
            "transkun": 9.0,
            "unknown_model": 1.8,
        }
    }), encoding="utf-8")

    weights = load_fusion_weights(path)

    assert weights["yourmt3"] == pytest.approx(1.2)
    assert weights["basic_pitch"] == pytest.approx(0.4)
    assert weights["transkun"] == DEFAULT_FUSION_WEIGHTS["transkun"]
    assert "unknown_model" not in weights


def test_calibration_requires_all_three_model_scores():
    with pytest.raises(ValueError, match="Missing reference F1"):
        derive_fusion_weights({"yourmt3": 0.9})
