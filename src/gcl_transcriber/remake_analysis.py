"""Build comparable musical fingerprints from audio and lead-note evidence."""
# ruff: noqa: I001
from __future__ import annotations

from collections.abc import Iterable

import librosa
import numpy as np

from .phrase_analysis import analyze_phrases
from .pianist import NoteEvidence, select_melodic_line
from .remake import MusicFingerprint
from .section_analysis import analyze_sections


# Krumhansl-Kessler profiles, rotated across the twelve tonic pitch classes.
_MAJOR_PROFILE = np.asarray(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
    dtype=np.float64,
)
_MINOR_PROFILE = np.asarray(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    dtype=np.float64,
)


def _key_pitch_class(chroma: np.ndarray) -> int | None:
    values = np.asarray(chroma, dtype=np.float64)
    if values.shape != (12,) or float(np.std(values)) < 1e-8:
        return None
    centered = values - np.mean(values)
    scores: list[tuple[float, int]] = []
    for tonic in range(12):
        tonic_scores = []
        for template in (_MAJOR_PROFILE, _MINOR_PROFILE):
            rotated = np.roll(template, tonic)
            rotated = rotated - np.mean(rotated)
            denominator = float(np.linalg.norm(centered) * np.linalg.norm(rotated))
            score = float(np.dot(centered, rotated) / denominator) if denominator else 0.0
            tonic_scores.append(score)
        # Major/minor mode ambiguity at the same tonic is not key ambiguity
        # for this pitch-class gate. Compare only distinct tonic candidates.
        scores.append((max(tonic_scores), tonic))
    scores.sort(reverse=True)
    # Ambiguous tonal centers are deliberately left unknown rather than guessed.
    if len(scores) > 1 and scores[0][0] - scores[1][0] < 0.025:
        return None
    return scores[0][1]


def _lead_activity(notes: list, duration: float) -> float:
    intervals = sorted(
        (
            max(0.0, float(note.start)),
            min(duration, float(note.end)),
        )
        for note in notes
        if float(note.end) > float(note.start)
    )
    if not intervals:
        return 0.0
    covered = 0.0
    current_start, current_end = intervals[0]
    for start, end in intervals[1:]:
        if start <= current_end:
            current_end = max(current_end, end)
        else:
            covered += max(0.0, current_end - current_start)
            current_start, current_end = start, end
    covered += max(0.0, current_end - current_start)
    return min(1.0, covered / duration)


def build_music_fingerprint(
    samples: np.ndarray,
    sample_rate: int,
    lead_note_evidence: Iterable,
) -> MusicFingerprint:
    """Extract a comparable fingerprint; lead notes must come from the lead-vocal path.

    Run this exact function and settings on both original and remake audio. The
    resulting fingerprint is evidence for a gate, not a musical-quality verdict.
    """
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if audio.size == 0 or not np.isfinite(audio).all():
        raise ValueError("audio must contain finite samples")
    duration = float(audio.size / sample_rate)
    if duration <= 0:
        raise ValueError("audio duration must be positive")

    raw_notes = [
        NoteEvidence(
            pitch=int(note.pitch),
            start=float(note.start),
            end=float(note.end),
            confidence=float(getattr(note, "confidence", 1.0)),
            velocity=int(getattr(note, "velocity", 80)),
            salience=float(getattr(note, "salience", 1.0)),
        )
        for note in lead_note_evidence
        if float(note.end) > float(note.start)
        and float(note.start) < duration
        and float(note.end) > 0
    ]
    # Convert polyphonic note evidence into one coherent melodic path. This
    # suppresses simultaneous chord tones and octave/overtonic jumps before
    # phrase-contour comparison; it does not invent missing notes.
    notes = select_melodic_line(
        raw_notes, minimum_pitch=48, maximum_pitch=90, onset_tolerance=0.085
    )
    chroma_frames = librosa.feature.chroma_stft(y=audio, sr=sample_rate)
    chroma_profile = np.mean(chroma_frames, axis=1).astype(np.float64)
    chroma_tuple = tuple(float(value) for value in chroma_profile)

    tempo_values = np.asarray(
        librosa.beat.tempo(y=audio, sr=sample_rate, aggregate=np.median),
        dtype=np.float64,
    ).reshape(-1)
    valid_tempos = tempo_values[np.isfinite(tempo_values) & (tempo_values > 0)]
    tempo = float(np.median(valid_tempos)) if valid_tempos.size else 120.0

    section_report = analyze_sections(audio, sample_rate, notes)
    phrase_report = analyze_phrases(notes)
    contour = tuple(
        interval
        for phrase in phrase_report.phrases
        for interval in phrase.intervals
    )
    return MusicFingerprint(
        duration_seconds=duration,
        tempo_bpm=tempo,
        key_pc=_key_pitch_class(chroma_profile),
        chroma_profile=chroma_tuple,
        section_boundaries=section_report.candidate_boundaries,
        lead_vocal_activity=_lead_activity(notes, duration),
        lead_melody_intervals=contour if contour else None,
    )


def build_music_fingerprint_from_vocal_stem(
    mix_audio_path,
    dry_vocal_stem_path,
) -> MusicFingerprint:
    """Transcribe an already-separated dry vocal stem and fingerprint its source mix.

    Callers must provide a real dry vocal stem, not pass the full mix and label
    it as vocals. Basic Pitch is an optional dependency in the ai extra.
    """
    from .audio import load_audio
    from .transcription import _basic_pitch_evidence

    mix = load_audio(mix_audio_path)
    vocal = load_audio(dry_vocal_stem_path)
    if abs(mix.duration_seconds - vocal.duration_seconds) > max(
        2.0, mix.duration_seconds * 0.10
    ):
        raise ValueError(
            "Dry vocal stem duration does not align with the source mix; "
            "check stem alignment before comparing melodies."
        )
    notes = _basic_pitch_evidence(vocal.source)
    if not notes:
        raise ValueError(
            "No lead-vocal notes were detected in the dry stem; "
            "the remake identity gate must fail closed."
        )
    return build_music_fingerprint(mix.samples, mix.sample_rate, notes)