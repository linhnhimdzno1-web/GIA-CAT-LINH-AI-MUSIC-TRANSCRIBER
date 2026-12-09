"""Remove echo/reverb from the isolated vocal stem with the UVR ONNX model.

The primary No Reverb stem is the only vocal source passed to melody recognition.
The Reverb residual is retained separately for A/B review and never mixed back.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from .uvr_deecho import DeEchoDriver

MODEL_FILENAME = "UVR-DeEcho-DeReverb.onnx"
MODEL_SHA256 = "fe64dfbbeb744cf8a648a25a473ce319bbfb59771eac01f4ff47a77312839bd3"
MODEL_SOURCE = (
    "https://github.com/santiquiroz/port-uvr-deecho-onnx/releases/tag/models-v1.1"
)
MODEL_SOURCE_COMMIT = "18fb966dfb3a2cd6097c7c2aa3f15d602b2b70f0"
SAMPLE_RATE = 44100


def _stats(samples: np.ndarray) -> dict[str, float | list[int]]:
    values = np.asarray(samples, dtype=np.float32)
    return {
        "shape": list(values.shape),
        "rms": round(float(np.sqrt(np.mean(np.square(values, dtype=np.float64)))), 7),
        "peak": round(float(np.max(np.abs(values))), 7),
    }


def verify_model_file(model_path: str | Path) -> Path:
    path = Path(model_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"UVR De-Echo ONNX model not found: {path}")
    hasher = hashlib.sha256()
    with path.open("rb") as model_file:
        for chunk in iter(lambda: model_file.read(1024 * 1024), b""):
            hasher.update(chunk)
    digest = hasher.hexdigest()
    if digest != MODEL_SHA256:
        raise ValueError(
            f"UVR De-Echo model SHA-256 mismatch: expected {MODEL_SHA256}, got {digest}"
        )
    return path



def validate_echo_outputs(
    no_echo: np.ndarray, echo: np.ndarray, expected_frames: int
) -> tuple[np.ndarray, np.ndarray]:
    """Validate aligned stereo outputs before writing either file."""
    clean = np.asarray(no_echo, dtype=np.float32)
    residual = np.asarray(echo, dtype=np.float32)
    expected_shape = (2, expected_frames)
    if clean.shape != expected_shape or residual.shape != expected_shape:
        raise RuntimeError(
            f"Unexpected de-echo output dimensions: no_echo={clean.shape}, "
            f"echo={residual.shape}; expected {expected_shape}."
        )
    if not np.isfinite(clean).all() or not np.isfinite(residual).all():
        raise RuntimeError("UVR De-Echo output contains NaN or infinite samples.")
    return clean, residual

def separate_echo_from_vocal_file(
    input_path: str | Path,
    no_echo_output: str | Path,
    echo_residual_output: str | Path,
    report_path: str | Path,
    model_path: str | Path,
    aggression: float = 5.0,
    execution_providers: list[object] | None = None,
) -> dict[str, object]:
    """Create a no-echo/no-reverb vocal candidate and a separate ambience residual.

    Input must be stereo 44.1 kHz float-decodable audio, which matches the
    Unblend worker's output contract. No time stretching or forced gating is used.
    """
    import onnxruntime as ort

    source = Path(input_path).expanduser().resolve()
    no_echo_path = Path(no_echo_output).expanduser().resolve()
    residual_path = Path(echo_residual_output).expanduser().resolve()
    report_file = Path(report_path).expanduser().resolve()
    graph = verify_model_file(model_path)
    if not source.is_file():
        raise FileNotFoundError(f"Vocal stem not found: {source}")

    mix, sample_rate = sf.read(source, dtype="float32", always_2d=True)
    if sample_rate != SAMPLE_RATE:
        raise ValueError(
            f"UVR De-Echo model requires {SAMPLE_RATE} Hz audio; got {sample_rate} Hz."
        )
    if mix.ndim != 2 or mix.shape[1] != 2 or mix.shape[0] == 0:
        raise ValueError(
            f"Vocal stem must be non-empty stereo [frames, 2]; got {mix.shape}."
        )
    if not np.isfinite(mix).all():
        raise ValueError("Vocal stem contains NaN or infinite audio samples.")
    peak = float(np.max(np.abs(mix)))
    if peak > 1.05:
        raise ValueError(f"Vocal stem peak {peak:.3f} is unexpectedly outside [-1, 1].")

    providers = execution_providers
    if providers is None:
        available = ort.get_available_providers()
        providers = []
        if "DmlExecutionProvider" in available:
            providers.append(("DmlExecutionProvider", {"device_id": 0}))
        providers.append("CPUExecutionProvider")

    session = ort.InferenceSession(str(graph), providers=providers)
    input_names = [entry.name for entry in session.get_inputs()]
    if "mag" not in input_names:
        raise RuntimeError(
            f"Unexpected UVR De-Echo ONNX input names: {input_names}; expected 'mag'."
        )

    def run_graph(window: np.ndarray) -> np.ndarray:
        outputs = session.run(None, {"mag": window})
        if not outputs:
            raise RuntimeError("UVR De-Echo ONNX model returned no output tensors.")
        return outputs[0]

    driver = DeEchoDriver(run_graph, aggression=aggression)
    no_echo, echo = driver.separate(mix.T, match_input_length=True)
    no_echo, echo = validate_echo_outputs(no_echo, echo, mix.shape[0])

    no_echo_path.parent.mkdir(parents=True, exist_ok=True)
    residual_path.parent.mkdir(parents=True, exist_ok=True)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    sf.write(no_echo_path, no_echo.T, SAMPLE_RATE, subtype="FLOAT")
    sf.write(residual_path, echo.T, SAMPLE_RATE, subtype="FLOAT")

    report: dict[str, object] = {
        "stage": "lead_vocal_echo_reverb_suppression",
        "model": MODEL_FILENAME,
        "model_sha256": MODEL_SHA256,
        "model_source": MODEL_SOURCE,
        "model_source_commit": MODEL_SOURCE_COMMIT,
        "runtime": "ONNX Runtime",
        "execution_provider": session.get_providers()[0],
        "aggression": aggression,
        "sample_rate": SAMPLE_RATE,
        "duration_seconds": round(mix.shape[0] / SAMPLE_RATE, 4),
        "policy": {
            "primary_output": "No Reverb",
            "secondary_output": "Reverb",
            "transcription_source": str(no_echo_path),
            "residual_saved_separately": True,
            "residual_mixed_back": False,
            "transcription_uses_residual": False,
            "note": (
                "No Reverb is the model's foreground/no-reverb candidate, not a "
                "guaranteed studio-isolated lead singer. The Reverb output is a "
                "model residual and may contain vocal/instrument artifacts."
            ),
        },
        "signals": {
            "input_vocal_stem": _stats(mix),
            "no_echo_no_reverb_candidate": _stats(no_echo.T),
            "echo_reverb_residual": _stats(echo.T),
        },
        "outputs": {
            "no_echo_vocal": str(no_echo_path),
            "echo_reverb_residual": str(residual_path),
        },
    }
    report_file.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report
