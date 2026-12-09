import numpy as np
import pytest

from gcl_transcriber.vocal_cleanup import select_dereverb_stems


def test_select_dereverb_stems_uses_dry_and_keeps_residual_separate():
    dry = np.ones((128, 2), dtype=np.float32)
    residual = np.full((128, 2), 0.1, dtype=np.float32)

    selected_dry, selected_residual, dry_name, residual_name = select_dereverb_stems(
        {"Dry": dry, "No Dry": residual}
    )

    assert dry_name == "Dry"
    assert residual_name == "No Dry"
    np.testing.assert_array_equal(selected_dry, dry)
    np.testing.assert_array_equal(selected_residual, residual)


def test_select_dereverb_stems_is_case_insensitive():
    dry = np.ones((32, 2), dtype=np.float32)
    residual = np.zeros((32, 2), dtype=np.float32)

    result = select_dereverb_stems({"DRY": dry, "REVERB": residual})

    assert result[2:] == ("DRY", "REVERB")


def test_select_dereverb_stems_rejects_missing_explicit_dry_pair():
    with pytest.raises(ValueError, match="must return named Dry"):
        select_dereverb_stems({"Vocals": np.ones((32, 2), dtype=np.float32)})


def test_select_dereverb_stems_rejects_dimension_mismatch():
    with pytest.raises(ValueError, match="dimensions differ"):
        select_dereverb_stems(
            {
                "Dry": np.ones((32, 2), dtype=np.float32),
                "No Dry": np.ones((31, 2), dtype=np.float32),
            }
        )


def test_select_dereverb_stems_rejects_non_finite_samples():
    dry = np.ones((32, 2), dtype=np.float32)
    dry[0, 0] = np.nan

    with pytest.raises(ValueError, match="finite, non-empty"):
        select_dereverb_stems(
            {"Dry": dry, "No Dry": np.zeros((32, 2), dtype=np.float32)}
        )
