"""Extract the lead singer from the separated vocal stem and reduce its reverb.

The first stage uses a karaoke RoFormer on the vocal-only stem, so the target
is the main singer rather than the complete vocal bus. The complementary stem
is kept as a diagnostic (backing / doubled / residual vocal material).
A second, conservative de-reverb model is applied to the extracted lead. The
original vocal stem and the pre-de-reverb lead are never overwritten.
"""
from __future__ import annotations

import argparse
import gc
import json
import logging
import os
import shutil
import time
from pathlib import Path
from typing import Sequence

import numpy as np
import soundfile as sf


DEFAULT_KARAOKE_MODEL = "bs_roformer_karaoke_anvuew.ckpt"
DEFAULT_DEREVERB_MODEL = (
    "dereverb_mel_band_roformer_less_aggressive_anvuew_sdr_18.8050.ckpt"
)


def select_lead_and_residual(stem_names: Sequence[str]) -> tuple[str, str]:
    """Choose a lead-vocal stem and its complement from a two-stem model."""
    names = [str(name) for name in stem_names if name]
    if len(names) < 2:
        raise ValueError(f"Lead/backing separation needs two stems; got {names!r}")

    def score(name: str) -> int:
        lowered = name.casefold().replace("_", " ").replace("-", " ")
        if any(token in lowered for token in ("back", "reverb", "echo", "instrument")):
            return -100
        value = 0
        if "lead" in lowered:
            value += 8
        if "vocal" in lowered or "voice" in lowered:
            value += 6
        return value

    ranked = sorted(names, key=score, reverse=True)
    if score(ranked[0]) <= 0 or score(ranked[0]) == score(ranked[1]):
        raise ValueError(
            "Could not identify a unique lead-vocal stem from model outputs: "
            f"{names!r}"
        )
    return ranked[0], next(name for name in names if name != ranked[0])


def select_dry_and_residual(stem_names: Sequence[str]) -> tuple[str, str | None]:
    """Choose the dry/clean output from a de-reverb model."""
    names = [str(name) for name in stem_names if name]
    if not names:
        raise ValueError("The de-reverb model returned no named stems.")
    if len(names) == 1:
        return names[0], None

    def score(name: str) -> int:
        lowered = name.casefold().replace("_", " ").replace("-", " ")
        if any(token in lowered for token in ("reverb", "echo", "wet", "residual")):
            return -100
        value = 0
        if "dry" in lowered or "clean" in lowered:
            value += 10
        if "vocal" in lowered or "voice" in lowered or "lead" in lowered:
            value += 4
        return value

    ranked = sorted(names, key=score, reverse=True)
    if score(ranked[0]) <= 0 or score(ranked[0]) == score(ranked[1]):
        raise ValueError(
            "Could not identify the dry lead stem from de-reverb model outputs: "
            f"{names!r}"
        )
    return ranked[0], next(name for name in names if name != ranked[0])


def _stem_names(separator) -> list[str]:
    model = separator.model_instance
    names = [
        getattr(model, "primary_stem_name", None),
        getattr(model, "secondary_stem_name", None),
    ]
    return list(dict.fromkeys(str(name) for name in names if name))


def _resolve_output(output_dir: Path, returned_paths: Sequence[str], stem: str) -> Path:
    """Resolve Audio Separator's custom output name across absolute/relative returns."""
    expected = output_dir / f"{stem}.wav"
    if expected.is_file():
        return expected
    for value in returned_paths:
        candidate = Path(value)
        candidates = [candidate, output_dir / candidate]
        for item in candidates:
            if item.is_file() and item.stem.casefold() == stem.casefold():
                return item.resolve()
    raise FileNotFoundError(
        f"Audio Separator did not publish the expected {stem}.wav in {output_dir}; "
        f"returned={list(returned_paths)!r}"
    )


def _audio_stats(path: Path) -> dict[str, object]:
    audio, sample_rate = sf.read(path, dtype="float32", always_2d=True)
    if audio.size == 0 or not np.isfinite(audio).all():
        raise ValueError(f"Invalid audio output: {path}")
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    return {
        "path": str(path),
        "sample_rate": int(sample_rate),
        "channels": int(audio.shape[1]),
        "duration_seconds": round(len(audio) / sample_rate, 4),
        "peak": round(peak, 6),
        "rms": round(rms, 6),
        "finite": True,
    }


def _make_separator(
    *,
    model_dir: Path,
    output_dir: Path,
    model_filename: str,
    device: str,
):
    from audio_separator.separator import Separator

    separator = Separator(
        log_level=logging.INFO,
        model_file_dir=str(model_dir),
        output_dir=str(output_dir),
        output_format="WAV",
        normalization_threshold=0.90,
        amplification_threshold=0.0,
        sample_rate=44100,
        use_soundfile=True,
        use_native_fp16=(device == "cuda"),
        mdxc_params={
            "segment_size": 256,
            "override_model_segment_size": False,
            "batch_size": 1,
            "overlap": 0.25,
            "pitch_shift": 0,
        },
    )
    separator.load_model(model_filename=model_filename)
    return separator


def _run_separator(
    *,
    audio_path: Path,
    output_dir: Path,
    model_dir: Path,
    model_filename: str,
    device: str,
    custom_names: dict[str, str],
):
    output_dir.mkdir(parents=True, exist_ok=True)
    separator = _make_separator(
        model_dir=model_dir,
        output_dir=output_dir,
        model_filename=model_filename,
        device=device,
    )
    stem_names = _stem_names(separator)
    returned = separator.separate(
        str(audio_path), custom_output_names=custom_names
    )
    return separator, stem_names, returned


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vocals", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--karaoke-model", default=DEFAULT_KARAOKE_MODEL)
    parser.add_argument("--dereverb-model", default=DEFAULT_DEREVERB_MODEL)
    args = parser.parse_args()

    source = args.vocals.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    model_dir = (
        args.model_dir.expanduser().resolve()
        if args.model_dir
        else (args.output_dir / ".audio-separator-models")
    )
    model_dir.mkdir(parents=True, exist_ok=True)

    # Set the device before importing torch through audio_separator.
    if args.device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
    import torch

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but Audio Separator cannot see an NVIDIA GPU.")

    source_info = sf.info(source)
    if source_info.frames < source_info.samplerate:
        raise ValueError("Vocal stem is too short to separate lead and backing voices.")

    started = time.perf_counter()
    karaoke_dir = args.output_dir / ".lead-vocal-split"
    separator, lead_candidates, karaoke_outputs = _run_separator(
        audio_path=source,
        output_dir=karaoke_dir,
        model_dir=model_dir,
        model_filename=args.karaoke_model,
        device=device,
        custom_names={},
    )
    lead_stem, residual_stem = select_lead_and_residual(lead_candidates)
    # Re-run with deterministic, readable output names. The model is already
    # loaded; this is intentionally the only file-processing call.
    karaoke_outputs = separator.separate(
        str(source),
        custom_output_names={
            lead_stem: "lead_vocal_raw",
            residual_stem: "backing_vocals_echo_residual",
        },
    )
    lead_raw = _resolve_output(
        karaoke_dir, karaoke_outputs, "lead_vocal_raw"
    )
    backing_residual = _resolve_output(
        karaoke_dir, karaoke_outputs, "backing_vocals_echo_residual"
    )
    karaoke_seconds = round(time.perf_counter() - started, 2)
    del separator
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    lead_raw_path = args.output_dir / "lead_vocal_raw.wav"
    backing_path = args.output_dir / "backing_vocals_echo_residual.wav"
    shutil.copy2(lead_raw, lead_raw_path)
    shutil.copy2(backing_residual, backing_path)

    dereverb_started = time.perf_counter()
    dereverb_applied = False
    dereverb_warning = None
    dereverb_seconds = 0.0
    dry_path = lead_raw_path
    reverb_residual_path: Path | None = None
    try:
        dereverb_dir = args.output_dir / ".lead-vocal-dereverb"
        dereverb_separator, dereverb_names, dereverb_outputs = _run_separator(
            audio_path=lead_raw_path,
            output_dir=dereverb_dir,
            model_dir=model_dir,
            model_filename=args.dereverb_model,
            device=device,
            custom_names={},
        )
        dry_stem, reverb_stem = select_dry_and_residual(dereverb_names)
        dereverb_custom = {dry_stem: "lead_vocal_dry"}
        if reverb_stem:
            dereverb_custom[reverb_stem] = "lead_vocal_reverb_residual"
        dereverb_outputs = dereverb_separator.separate(
            str(lead_raw_path), custom_output_names=dereverb_custom
        )
        dry_path = _resolve_output(
            dereverb_dir, dereverb_outputs, "lead_vocal_dry"
        )
        if reverb_stem:
            reverb_residual_path = _resolve_output(
                dereverb_dir, dereverb_outputs, "lead_vocal_reverb_residual"
            )
        dereverb_applied = True
        del dereverb_separator
    except Exception as error:  # Keep the extracted lead usable if de-reverb fails.
        dereverb_warning = f"{type(error).__name__}: {error}"
        print(
            "WARNING: lead vocal separation succeeded, but de-reverb failed; "
            f"falling back to the unprocessed lead. {dereverb_warning}"
        )
    finally:
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    dereverb_seconds = round(time.perf_counter() - dereverb_started, 2)

    final_lead = args.output_dir / "lead_vocal.wav"
    shutil.copy2(dry_path, final_lead)
    final_reverb_residual = None
    if reverb_residual_path and reverb_residual_path.is_file():
        final_reverb_residual = args.output_dir / "lead_vocal_reverb_residual.wav"
        shutil.copy2(reverb_residual_path, final_reverb_residual)

    input_stats = _audio_stats(source)
    lead_stats = _audio_stats(final_lead)
    backing_stats = _audio_stats(backing_path)
    if abs(
        float(lead_stats["duration_seconds"])
        - float(input_stats["duration_seconds"])
    ) > 0.25:
        raise RuntimeError("Lead-vocal separation changed the track duration by more than 250 ms.")
    if float(lead_stats["rms"]) < 1e-5:
        raise RuntimeError("Lead-vocal output is nearly silent.")

    report = {
        "input_vocal_stem": str(source),
        "device": device,
        "models": {
            "lead_backing": args.karaoke_model,
            "dereverb": args.dereverb_model,
        },
        "lead_backing_stems": {
            "lead_stem_name": lead_stem,
            "residual_stem_name": residual_stem,
        },
        "dereverb": {
            "applied": dereverb_applied,
            "warning": dereverb_warning,
            "seconds": dereverb_seconds,
        },
        "runtime_seconds": {
            "lead_backing": karaoke_seconds,
            "dereverb": dereverb_seconds,
            "total": round(time.perf_counter() - started, 2),
        },
        "outputs": {
            "lead_vocal": str(final_lead),
            "lead_vocal_before_dereverb": str(lead_raw_path),
            "backing_vocals_and_echo_residual": str(backing_path),
            "lead_vocal_reverb_residual": (
                str(final_reverb_residual) if final_reverb_residual else None
            ),
        },
        "audio": {
            "input_vocals": input_stats,
            "lead_vocal": lead_stats,
            "backing_vocals_and_echo_residual": backing_stats,
        },
        "policy": {
            "lead_vocal_selected_from_vocal_only_stem": True,
            "complementary_vocal_residual_kept_separate": True,
            "de_reverb_is_applied_after_lead_selection": dereverb_applied,
            "raw_vocal_stem_preserved": True,
            "pre_dereverb_lead_preserved": True,
            "instrumental_stem_is_not_mixed_back_into_lead": True,
        },
        "note": (
            "The lead/backing model runs on the vocal-only stem. Its secondary "
            "output is a residual that can contain backing vocals, doubles, echo "
            "and separation leakage; it is not assumed to be pure reverb. The "
            "de-reverb model is applied only to the selected lead. Listen to the "
            "raw lead and final lead before treating the final stem as ground truth."
        ),
    }
    report_path = args.output_dir / "lead_vocal_extraction_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
