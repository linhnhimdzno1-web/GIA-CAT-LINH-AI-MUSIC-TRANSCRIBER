"""Isolated Unblend worker: split a full mix into vocals and instrumental.

Run this script only inside the dedicated Python 3.11+ Unblend environment.
It deliberately does not import the main application's PyTorch stack.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf


def _ffmpeg_executable() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        executable = shutil.which("ffmpeg")
        if executable:
            return executable
        raise RuntimeError(
            "FFmpeg was not found. Install imageio-ffmpeg in the worker environment "
            "or provide ffmpeg on PATH."
        )


def _array(tensor) -> np.ndarray:
    return tensor.detach().float().cpu().numpy()


def _stats(signal: np.ndarray) -> dict[str, float | list[int]]:
    values = np.asarray(signal, dtype=np.float32)
    return {
        "shape": list(values.shape),
        "rms": round(float(np.sqrt(np.mean(np.square(values, dtype=np.float64)))), 7),
        "peak": round(float(np.max(np.abs(values))), 7),
        "finite_ratio": round(float(np.isfinite(values).mean()), 6),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="cpu")
    parser.add_argument("--chunk-batch-size", type=int, default=1)
    args = parser.parse_args()

    source = args.audio.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if args.chunk_batch_size < 1:
        raise ValueError("--chunk-batch-size must be positive")

    import torch
    from unblend import Separator, default_device

    device = default_device() if args.device == "auto" else args.device
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is not available in this worker.")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    started = time.perf_counter()
    separator = Separator(
        model="melband_roformer_kim",
        device=device,
        dtype="auto",
        chunk_batch_size=args.chunk_batch_size,
        custom_kernels=False,
    )
    # Decode with FFmpeg + SoundFile and pass a tensor to Unblend. This avoids
    # TorchCodec's native FFmpeg/CUDA loader, which is version-sensitive across
    # CPU runners and the user's older CUDA 12.6 driver.
    ffmpeg_exe = _ffmpeg_executable()
    with tempfile.TemporaryDirectory(prefix="gcl_unblend_") as temp_dir:
        decoded_path = Path(temp_dir) / "input_44100_stereo.wav"
        subprocess.run(
            [
                ffmpeg_exe, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(source), "-ar", "44100", "-ac", "2",
                "-c:a", "pcm_f32le", str(decoded_path),
            ],
            check=True,
        )
        audio, input_rate = sf.read(
            decoded_path, dtype="float32", always_2d=True
        )
    audio_tensor = torch.from_numpy(
        np.ascontiguousarray(audio.T, dtype=np.float32)
    )
    separated = separator.separate(
        (audio_tensor, int(input_rate)),
        shifts=0,
        seed=20261209,
        chunk_batch_size=args.chunk_batch_size,
    )
    elapsed = time.perf_counter() - started

    required = {"vocals", "other"}
    available = set(separated.sources)
    missing = sorted(required - available)
    if missing:
        raise RuntimeError(
            f"Vocal separator returned missing stems {missing}; available={sorted(available)}"
        )

    vocals = _array(separated.sources["vocals"])
    instrumental = _array(separated.sources["other"])
    mixture = _array(separated.original)
    if vocals.shape != instrumental.shape or vocals.shape != mixture.shape:
        raise RuntimeError(
            "Stem shapes do not match: "
            f"vocals={vocals.shape}, other={instrumental.shape}, mix={mixture.shape}"
        )
    for label, values in (
        ("vocals", vocals), ("other", instrumental), ("mixture", mixture)
    ):
        if not np.isfinite(values).all():
            raise RuntimeError(f"{label} stem contains NaN or infinite samples.")
        if not values.size:
            raise RuntimeError(f"{label} stem is empty.")

    reconstructed = vocals + instrumental
    mix_norm = float(np.linalg.norm(mixture.astype(np.float64))) + 1e-12
    residual_norm = float(
        np.linalg.norm((reconstructed - mixture).astype(np.float64))
    )
    dot = float(
        np.vdot(
            mixture.astype(np.float64).ravel(),
            reconstructed.astype(np.float64).ravel(),
        ).real
    )
    reconstructed_norm = float(
        np.linalg.norm(reconstructed.astype(np.float64))
    ) + 1e-12
    cosine = dot / (mix_norm * reconstructed_norm)

    vocals_path = args.output_dir / "vocals.wav"
    instrumental_path = args.output_dir / "instrumental.wav"
    sf.write(vocals_path, vocals.T, int(separated.sample_rate), subtype="FLOAT")
    sf.write(instrumental_path, instrumental.T, int(separated.sample_rate), subtype="FLOAT")

    report = {
        "model": "melband_roformer_kim",
        "model_weight_license": "MIT (as declared in Unblend's model registry)",
        "audio": source.name,
        "device": device,
        "elapsed_seconds": round(elapsed, 2),
        "sample_rate": int(separated.sample_rate),
        "chunk_batch_size": int(args.chunk_batch_size),
        "stems": {
            "vocals": _stats(vocals),
            "instrumental": _stats(instrumental),
            "input_mix": _stats(mixture),
        },
        "mixture_reconstruction": {
            "relative_l2_error": round(residual_norm / mix_norm, 6),
            "cosine_similarity": round(float(cosine), 6),
            "note": (
                "A diagnostic of mixture consistency only. It does not measure "
                "whether vocals/instrumental content was assigned to the correct stem."
            ),
        },
        "outputs": {
            "vocals": str(vocals_path),
            "instrumental": str(instrumental_path),
        },
        "next_stage": (
            "Transcribe both stems independently. Keep their model/source provenance; "
            "do not flatten them back into an unlabelled note pool."
        ),
    }
    report_path = args.output_dir / "separation_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
