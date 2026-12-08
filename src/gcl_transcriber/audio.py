"""Validated audio loading and lightweight signal inspection."""

from dataclasses import dataclass
import subprocess
from pathlib import Path

import librosa
import numpy as np

SUPPORTED_SUFFIXES = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aiff", ".aif"}


@dataclass(frozen=True)
class AudioBuffer:
    samples: np.ndarray
    sample_rate: int
    source: Path

    @property
    def duration_seconds(self) -> float:
        return float(self.samples.shape[-1] / self.sample_rate)


@dataclass(frozen=True)
class AudioSummary:
    duration_seconds: float
    sample_rate: int
    channels: int
    peak_amplitude: float
    rms_amplitude: float


def load_audio(path: str | Path, sample_rate: int = 22050) -> AudioBuffer:
    """Load supported audio as finite float32 mono samples."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Audio file does not exist: {source}")
    if source.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported audio format: {source.suffix}")
    try:
        samples, actual_rate = librosa.load(source, sr=sample_rate, mono=True)
    except Exception as decode_error:  # noqa: BLE001 - retry with bundled FFmpeg
        try:
            import imageio_ffmpeg

            command = [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-v", "error",
                "-i", str(source),
                "-f", "f32le",
                "-acodec", "pcm_f32le",
                "-ac", "1",
                "-ar", str(sample_rate),
                "pipe:1",
            ]
            decoded = subprocess.run(
                command, check=True, capture_output=True, timeout=900
            )
            samples = np.frombuffer(decoded.stdout, dtype="<f4").copy()
            actual_rate = sample_rate
        except Exception as ffmpeg_error:  # noqa: BLE001 - return a useful combined error
            raise RuntimeError(
                f"Không thể giải mã audio bằng librosa hoặc FFmpeg: "
                f"{decode_error}; {ffmpeg_error}"
            ) from ffmpeg_error
    if samples.size == 0:
        raise ValueError("Audio file contains no decodable samples")
    samples = np.asarray(samples, dtype=np.float32)
    if not np.isfinite(samples).all():
        raise ValueError("Audio contains invalid numeric samples")
    return AudioBuffer(samples, actual_rate, source)


def summarize_audio(audio: AudioBuffer) -> AudioSummary:
    """Return basic signal statistics; this is not a musical transcription."""
    samples = np.asarray(audio.samples, dtype=np.float32)
    if samples.size == 0:
        raise ValueError("Cannot summarize empty audio")
    return AudioSummary(
        duration_seconds=audio.duration_seconds,
        sample_rate=audio.sample_rate,
        channels=1,
        peak_amplitude=float(np.max(np.abs(samples))),
        rms_amplitude=float(np.sqrt(np.mean(np.square(samples)))),
    )
