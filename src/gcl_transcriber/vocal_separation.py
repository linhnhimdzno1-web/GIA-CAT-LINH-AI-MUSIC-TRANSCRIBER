"""Local vocal separation adapter with GPU-aware Demucs execution.

The original recording is immutable. Separation outputs and a provenance
manifest are written to a dedicated output directory. CUDA out-of-memory
failures retry on CPU rather than returning a partial vocal stem.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path


@dataclass(frozen=True)
class VocalSeparationResult:
    source_path: Path
    vocals_path: Path
    accompaniment_path: Path
    manifest_path: Path
    model: str
    device_used: str
    retried_on_cpu: bool


class VocalSeparationError(RuntimeError):
    """Raised when vocal separation fails or produces invalid stems."""


class DemucsVocalSeparator:
    """Separate lead vocals from accompaniment using the local Demucs CLI.

    The default htdemucs model is split into short segments for GPUs with
    6 GB VRAM. A CUDA OOM triggers one deterministic CPU retry. Demucs is an
    optional dependency; install it with the project's [separation] extra.
    """

    def __init__(
        self,
        *,
        model: str = "htdemucs",
        device: str = "auto",
        segment_seconds: int = 6,
        shifts: int = 1,
        overlap: float = 0.25,
        timeout_seconds: float = 7200.0,
        runner: Callable = subprocess.run,
    ) -> None:
        if not model.strip():
            raise ValueError("model must not be empty")
        if device not in {"auto", "cuda", "cpu"}:
            raise ValueError("device must be auto, cuda, or cpu")
        if not 1 <= segment_seconds <= 7:
            raise ValueError("segment_seconds must be between 1 and 7 for htdemucs")
        if shifts < 1:
            raise ValueError("shifts must be at least 1")
        if not 0.0 <= overlap < 1.0:
            raise ValueError("overlap must be in [0, 1)")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.model = model
        self.device = device
        self.segment_seconds = segment_seconds
        self.shifts = shifts
        self.overlap = overlap
        self.timeout_seconds = timeout_seconds
        self.runner = runner

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _is_cuda_oom(error: Exception) -> bool:
        message = (
            f"{getattr(error, 'stdout', '') or ''}\n"
            f"{getattr(error, 'stderr', '') or ''}\n{error}"
        ).lower()
        return any(
            phrase in message
            for phrase in (
                "cuda out of memory",
                "cuda error: out of memory",
                "out of memory",
                "cudnn_status_alloc_failed",
            )
        )

    @staticmethod
    def _resolve_device(requested: str) -> str:
        if requested != "auto":
            return requested
        try:
            import torch
        except ImportError:
            return "cpu"
        return "cuda" if torch.cuda.is_available() else "cpu"

    def _command(self, source: Path, output_dir: Path, device: str) -> list[str]:
        return [
            sys.executable,
            "-m",
            "demucs.separate",
            "--name",
            self.model,
            "--two-stems",
            "vocals",
            "--device",
            device,
            "--segment",
            str(self.segment_seconds),
            "--shifts",
            str(self.shifts),
            "--overlap",
            str(self.overlap),
            "--float32",
            "--out",
            str(output_dir),
            str(source),
        ]

    def _run_demucs(self, source: Path, output_dir: Path, device: str) -> None:
        """Run Demucs without relaunching the frozen Studio executable.

        In a PyInstaller build, sys.executable points to the GIA CAT LINH GUI
        executable, not to python.exe. Spawning [sys.executable, -m,
        demucs.separate] would therefore open a second Studio window. Call the
        same upstream Demucs CLI entry point in-process in the existing
        transcription worker instead. Source checkouts keep the subprocess path.
        """
        command = self._command(source, output_dir, device)
        if getattr(sys, "frozen", False):
            output = StringIO()
            try:
                from demucs.separate import main as demucs_main

                # command[0:3] is: frozen-exe, -m, demucs.separate.
                # The upstream main(opts) accepts the remaining CLI arguments.
                # A --windowed PyInstaller app has no console streams, so capture
                # Demucs/tqdm output instead of allowing writes to None stdout/stderr.
                with redirect_stdout(output), redirect_stderr(output):
                    demucs_main(command[3:])
            except SystemExit as error:
                code = error.code if isinstance(error.code, int) else 1
                if code:
                    details = output.getvalue().strip()
                    raise VocalSeparationError(
                        f"Demucs exited with status {code} inside the Studio process. "
                        f"{details[-2000:]}"
                    ) from error
            except Exception as error:  # noqa: BLE001 - wrap in-process CLI failures
                details = output.getvalue().strip()
                raise VocalSeparationError(
                    f"Demucs failed inside the frozen Studio process: {error}. "
                    f"{details[-2000:]}"
                ) from error
        else:
            self.runner(
                command,
                check=True,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
            )

    def separate(
        self,
        source_path: str | Path,
        output_dir: str | Path,
    ) -> VocalSeparationResult:
        """Create vocals.wav and no_vocals.wav without modifying the source."""
        source = Path(source_path).expanduser().resolve()
        if not source.is_file():
            raise FileNotFoundError(f"Audio file does not exist: {source}")
        output = Path(output_dir).expanduser().resolve()
        output.mkdir(parents=True, exist_ok=True)

        device = self._resolve_device(self.device)
        retried_on_cpu = False
        try:
            self._run_demucs(source, output, device)
        except Exception as error:
            if device == "cuda" and self._is_cuda_oom(error):
                retried_on_cpu = True
                device = "cpu"
                try:
                    self._run_demucs(source, output, device)
                except Exception as retry_error:
                    raise VocalSeparationError(
                        f"Demucs failed on CUDA and CPU retry: {retry_error}"
                    ) from retry_error
            else:
                if isinstance(error, subprocess.TimeoutExpired):
                    raise VocalSeparationError(
                        f"Demucs exceeded the {self.timeout_seconds:.0f}s time limit."
                    ) from error
                details = (
                    getattr(error, "stderr", None)
                    or getattr(error, "stdout", None)
                    or str(error)
                ).strip()
                if "no module named demucs" in details.lower():
                    raise VocalSeparationError(
                        'Demucs chưa được cài. Hãy cài bằng: pip install -e ".[separation]"'
                    ) from error
                raise VocalSeparationError(f"Demucs separation failed: {details}") from error

        track_dir = output / self.model / source.stem
        vocals = track_dir / "vocals.wav"
        accompaniment = track_dir / "no_vocals.wav"
        if not vocals.is_file() or not accompaniment.is_file():
            raise VocalSeparationError(
                "Demucs completed without both expected stems: vocals.wav and no_vocals.wav."
            )
        if vocals.stat().st_size < 1024 or accompaniment.stat().st_size < 1024:
            raise VocalSeparationError("Demucs produced an empty or truncated stem.")

        try:
            import librosa

            source_duration = float(librosa.get_duration(path=str(source)))
            vocal_duration = float(librosa.get_duration(path=str(vocals)))
            accompaniment_duration = float(librosa.get_duration(path=str(accompaniment)))
        except Exception as error:
            raise VocalSeparationError(f"Cannot validate separated stem audio: {error}") from error
        tolerance = max(1.0, source_duration * 0.03)
        if (
            source_duration <= 0
            or abs(source_duration - vocal_duration) > tolerance
            or abs(source_duration - accompaniment_duration) > tolerance
        ):
            raise VocalSeparationError(
                "Separated stems are not aligned with the source duration."
            )

        manifest = {
            "source_name": source.name,
            "source_sha256": self._sha256(source),
            "model": self.model,
            "device_requested": self.device,
            "device_used": device,
            "retried_on_cpu": retried_on_cpu,
            "segment_seconds": self.segment_seconds,
            "shifts": self.shifts,
            "overlap": self.overlap,
            "source_duration_seconds": source_duration,
            "vocals_sha256": self._sha256(vocals),
            "accompaniment_sha256": self._sha256(accompaniment),
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        manifest_path = output / f"{source.stem}.separation.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return VocalSeparationResult(
            source_path=source,
            vocals_path=vocals,
            accompaniment_path=accompaniment,
            manifest_path=manifest_path,
            model=self.model,
            device_used=device,
            retried_on_cpu=retried_on_cpu,
        )
