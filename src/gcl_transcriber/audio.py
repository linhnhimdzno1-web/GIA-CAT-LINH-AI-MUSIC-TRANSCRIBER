"""Validated audio loading and lightweight signal inspection."""

from dataclasses import dataclass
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
    samples, actual_rate = librosa.load(source, sr=sample_rate, mono=True)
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
