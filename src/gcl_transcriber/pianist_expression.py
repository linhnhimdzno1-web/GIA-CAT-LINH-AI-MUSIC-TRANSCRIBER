"""Phrase- and beat-aware velocity shaping for source-derived piano parts.

Pitch and timing are intentionally immutable here. The pass adds only restrained
performance dynamics from the audio beat grid and detected phrase boundaries, with a firmer attack curve.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pretty_midi


@dataclass(frozen=True)
class DynamicsReport:
    notes_adjusted: int
    phrase_starts_accented: int
    beat_accents_applied: int
    pitch_or_timing_changed: bool = False


def apply_musical_dynamics(
    midi: pretty_midi.PrettyMIDI,
    beat_times: np.ndarray,
    *,
    phrase_gap_seconds: float = 0.42,
    max_velocity_change: int = 10,
) -> DynamicsReport:
    """Give piano notes a firmer attack with controlled metrical accents.

    A small baseline lift sharpens every onset; stronger downbeats and phrase
    re-entries receive extra emphasis. Off-beats are restrained so the result
    stays punchy without turning every note into an equal-volume hammer strike.
    Pitch and note timing are never changed here.
    """
    beats = np.asarray(beat_times, dtype=float).reshape(-1)
    beats = beats[np.isfinite(beats)]
    beats.sort()
    if phrase_gap_seconds <= 0:
        raise ValueError("phrase_gap_seconds must be positive")
    if not 0 <= max_velocity_change <= 15:
        raise ValueError("max_velocity_change must be between 0 and 15")
    if beats.size < 2:
        return DynamicsReport(0, 0, 0)

    adjusted = phrase_starts = beat_accents = 0
    beat_period = float(np.median(np.diff(beats)))
    if not 0.30 <= beat_period <= 1.20:
        return DynamicsReport(0, 0, 0)

    for track in midi.instruments:
        if track.is_drum or not track.notes:
            continue
        ordered = sorted(track.notes, key=lambda note: (note.start, note.pitch))
        previous_end: float | None = None
        for note in ordered:
            original = int(note.velocity)
            # Gentle attack lift on every note; the beat grid adds hierarchy.
            delta = 2
            beat_index = int(np.argmin(np.abs(beats - note.start)))
            beat_distance = abs(float(beats[beat_index]) - note.start)
            if beat_distance <= beat_period * 0.22:
                # A detected beat is stronger than an inferred subdivision.
                phase = beat_index % 4
                delta += 6 if phase == 0 else (3 if phase == 2 else 0)
                beat_accents += 1
            elif beat_distance <= beat_period * 0.48:
                delta -= 2
            if previous_end is not None and note.start - previous_end >= phrase_gap_seconds:
                delta += 3
                phrase_starts += 1
            delta = max(-max_velocity_change, min(max_velocity_change, delta))
            note.velocity = int(np.clip(original + delta, 1, 127))
            if note.velocity != original:
                adjusted += 1
            previous_end = max(previous_end or 0.0, note.end)

    return DynamicsReport(adjusted, phrase_starts, beat_accents)
