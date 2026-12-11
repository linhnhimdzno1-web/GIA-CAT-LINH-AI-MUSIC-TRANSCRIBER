"""Coarse source-audio versus MIDI activity coverage diagnostics.

This is an omission alarm, not vocal transcription accuracy: audio activity may
come from vocals, instruments or percussion. It deliberately reports evidence
windows rather than inventing missing pitches or claiming phrase-level truth.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pretty_midi


def summarize_source_activity_coverage(
    samples: np.ndarray,
    sample_rate: int,
    midi: pretty_midi.PrettyMIDI,
    *,
    window_seconds: float = 1.5,
    hop_seconds: float = 0.75,
    relative_rms_threshold: float = 0.22,
    absolute_rms_floor: float = 0.008,
) -> dict[str, Any]:
    """Flag active source-audio windows with no overlapping MIDI note activity."""
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if window_seconds <= 0 or hop_seconds <= 0:
        raise ValueError("window_seconds and hop_seconds must be positive")
    if not 0 < relative_rms_threshold <= 1 or absolute_rms_floor < 0:
        raise ValueError("invalid RMS activity threshold")
    duration = audio.size / sample_rate
    if duration <= 0:
        raise ValueError("audio samples must not be empty")

    frame_size = max(1, int(round(window_seconds * sample_rate)))
    hop_size = max(1, int(round(hop_seconds * sample_rate)))
    windows: list[tuple[float, float, float]] = []
    for start_sample in range(0, audio.size, hop_size):
        end_sample = min(audio.size, start_sample + frame_size)
        if end_sample <= start_sample:
            continue
        frame = audio[start_sample:end_sample]
        rms = float(np.sqrt(np.mean(np.square(frame, dtype=np.float64))))
        start = start_sample / sample_rate
        end = end_sample / sample_rate
        windows.append((start, end, rms))
        if end_sample == audio.size:
            break

    positive = [rms for _, _, rms in windows if rms > 1e-9]
    reference_rms = float(np.percentile(positive, 70)) if positive else 0.0
    threshold = max(absolute_rms_floor, reference_rms * relative_rms_threshold)
    notes = [
        note
        for instrument in midi.instruments
        for note in instrument.notes
        if note.end > note.start
    ]
    active_windows = []
    uncovered_windows = []
    for start, end, rms in windows:
        if rms < threshold:
            continue
        row = {
            "start_seconds": round(start, 3),
            "end_seconds": round(end, 3),
            "rms": round(rms, 6),
        }
        active_windows.append(row)
        if not any(note.start < end and note.end > start for note in notes):
            uncovered_windows.append(row)

    covered = len(active_windows) - len(uncovered_windows)
    ratio = covered / len(active_windows) if active_windows else 1.0
    return {
        "method": "sliding_rms_activity_vs_any_midi_note",
        "interpretation": (
            "Coarse source activity coverage only; active audio may be vocal, "
            "instrumental or percussion. This does not prove melody/phrase accuracy."
        ),
        "audio_duration_seconds": round(duration, 3),
        "window_seconds": window_seconds,
        "hop_seconds": hop_seconds,
        "activity_rms_threshold": round(threshold, 6),
        "active_source_windows": len(active_windows),
        "covered_source_windows": covered,
        "uncovered_source_windows": len(uncovered_windows),
        "coverage_ratio": round(ratio, 4),
        "uncovered_intervals": uncovered_windows,
    }
