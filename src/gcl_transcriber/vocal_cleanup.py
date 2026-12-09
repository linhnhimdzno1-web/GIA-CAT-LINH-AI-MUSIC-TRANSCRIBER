"""Dry-lead vocal extraction for echo/reverb reduction.

The expensive separator dependency is imported lazily so the desktop app and its
normal test suite do not need to install the optional audio-separator package.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

import numpy as np
import soundfile as sf

DEREVERB_MODEL = "UVR-De-Reverb-aufr33-jarredou.pth"


def select_dereverb_stems(
    stems: Mapping[str, np.ndarray],
) -> tuple[np.ndarray, np.ndarray, str, str]:
    """Return the model's explicitly named dry and residual stems.

    The UVR model metadata identifies its primary target as Dry. The paired
    No Dry output is retained as a residual for A/B review, not mixed back into
    the lead vocal or used for transcription.
    """
    names = {str(name).strip().casefold(): str(name) for name in stems}
    dry_name = names.get("dry")
    residual_name = names.get("no dry") or names.get("reverb") or names.get("wet")
    if dry_name is None or residual_name is None:
        raise ValueError(
            "De-reverb model must return named Dry and No Dry/Reverb stems; "
            f"received: {sorted(map(str, stems.keys()))}"
        )

    dry = np.asarray(stems[dry_name], dtype=np.float32)
    residual = np.asarray(stems[residual_name], dtype=np.float32)
    if dry.ndim != 2 or residual.ndim != 2:
        raise ValueError("De-reverb stems must be 2-D (frames, channels) arrays.")
    if dry.shape != residual.shape:
        raise ValueError(
            f"De-reverb stem dimensions differ: dry={dry.shape}, residual={residual.shape}"
        )
    if not dry.size or not np.isfinite(dry).all() or not np.isfinite(residual).all():
        raise ValueError("De-reverb stems must contain finite, non-empty audio.")
    return dry, residual, dry_name, residual_name


def _signal_stats(samples: np.ndarray) -> dict[str, float | list[int]]:
    values = np.asarray(samples, dtype=np.float32)
    return {
        "shape": list(values.shape),
        "rms": round(float(np.sqrt(np.mean(np.square(values, dtype=np.float64)))), 7),
        "peak": round(float(np.max(np.abs(values))), 7),
    }


def separate_dry_vocal_file(
    input_path: str | Path,
    dry_output: str | Path,
    residual_output: str | Path,
    report_path: str | Path,
    model_directory: str | Path,
) -> dict[str, object]:
    """Run UVR de-reverb on an already isolated vocal stem and save both outputs."""
    source = Path(input_path).expanduser().resolve()
    dry_path = Path(dry_output).expanduser().resolve()
    residual_path = Path(residual_output).expanduser().resolve()
    report_file = Path(report_path).expanduser().resolve()
    models = Path(model_directory).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)

    # Import only in the dedicated vocal-cleanup worker environment.
    from audio_separator.separator import Separator

    audio, sample_rate = sf.read(source, dtype="float32", always_2d=True)
    if audio.size == 0 or not np.isfinite(audio).all():
        raise ValueError("Input vocal stem must contain finite, non-empty audio.")

    separator = Separator(
        output_dir=str(dry_path.parent),
        model_file_dir=str(models),
        output_format="WAV",
        sample_rate=int(sample_rate),
        normalization_threshold=1.0,
        amplification_threshold=0.0,
        use_soundfile=True,
        vr_params={
            "batch_size": 1,
            "window_size": 512,
            "aggression": 5,
            "enable_tta": False,
            "enable_post_process": False,
            "post_process_threshold": 0.2,
            "high_end_process": False,
        },
    )
    separator.load_model(DEREVERB_MODEL)
    stems = separator.separate_numpy(audio, sample_rate=int(sample_rate))
    dry, residual, dry_name, residual_name = select_dereverb_stems(stems)

    expected_frames = audio.shape[0]
    if abs(dry.shape[0] - expected_frames) > max(2, int(sample_rate * 0.05)):
        raise RuntimeError(
            "De-reverb output duration differs from input by more than 50 ms: "
            f"input={expected_frames} frames, output={dry.shape[0]} frames."
        )

    dry_path.parent.mkdir(parents=True, exist_ok=True)
    residual_path.parent.mkdir(parents=True, exist_ok=True)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    sf.write(dry_path, dry, int(sample_rate), subtype="FLOAT")
    sf.write(residual_path, residual, int(sample_rate), subtype="FLOAT")

    report: dict[str, object] = {
        "stage": "dry_lead_vocal_de_reverb",
        "model": DEREVERB_MODEL,
        "library": "audio-separator",
        "input": str(source),
        "sample_rate": int(sample_rate),
        "duration_seconds": round(expected_frames / sample_rate, 4),
        "input_channels": int(audio.shape[1]),
        "primary_stem_name": dry_name,
        "secondary_stem_name": residual_name,
        "policy": {
            "transcription_source": str(dry_path),
            "secondary_residual_is_not_mixed_back": True,
            "secondary_residual_is_not_used_for_melody_transcription": True,
            "note": (
                "The model's Dry stem is the lead-vocal candidate. The paired "
                "No Dry/Reverb stem is retained separately for listening review; "
                "it is a model residual and is not guaranteed to contain reverb only."
            ),
        },
        "signals": {
            "input": _signal_stats(audio),
            "dry_lead_vocal": _signal_stats(dry),
            "reverb_residual": _signal_stats(residual),
        },
        "outputs": {
            "dry_lead_vocal": str(dry_path),
            "reverb_residual": str(residual_path),
        },
    }
    report_file.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report
