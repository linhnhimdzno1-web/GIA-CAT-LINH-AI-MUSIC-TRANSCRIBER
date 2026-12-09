import numpy as np
import pytest

from gcl_transcriber.vocal_cleanup import (
    MODEL_SHA256,
    validate_echo_outputs,
    verify_model_file,
)


def test_validate_echo_outputs_accepts_aligned_stereo_stems():
    no_echo = np.ones((2, 128), dtype=np.float32)
    residual = np.full((2, 128), 0.1, dtype=np.float32)

    clean, echo = validate_echo_outputs(no_echo, residual, expected_frames=128)

    np.testing.assert_array_equal(clean, no_echo)
    np.testing.assert_array_equal(echo, residual)


def test_validate_echo_outputs_rejects_mismatched_durations():
    with pytest.raises(RuntimeError, match="Unexpected de-echo output dimensions"):
        validate_echo_outputs(
            np.ones((2, 128), dtype=np.float32),
            np.ones((2, 127), dtype=np.float32),
            expected_frames=128,
        )


def test_validate_echo_outputs_rejects_mono_or_wrong_channel_layout():
    with pytest.raises(RuntimeError, match="Unexpected de-echo output dimensions"):
        validate_echo_outputs(
            np.ones((128,), dtype=np.float32),
            np.ones((2, 128), dtype=np.float32),
            expected_frames=128,
        )


def test_validate_echo_outputs_rejects_non_finite_audio():
    no_echo = np.ones((2, 128), dtype=np.float32)
    no_echo[0, 0] = np.nan

    with pytest.raises(RuntimeError, match="NaN or infinite"):
        validate_echo_outputs(
            no_echo, np.zeros((2, 128), dtype=np.float32), expected_frames=128
        )


def test_verify_model_file_rejects_unexpected_model_hash(tmp_path):
    model = tmp_path / "wrong.onnx"
    model.write_bytes(b"not the pinned ONNX graph")

    with pytest.raises(ValueError, match=MODEL_SHA256):
        verify_model_file(model)
