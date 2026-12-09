"""Explainable music-theory analysis primitives.

The functions in this module produce hypotheses, not ground truth. They keep
confidence and runner-up alternatives so callers can expose uncertainty rather
than forcing a key or chord label onto ambiguous audio.
"""
from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np

PITCH_CLASS_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# Krumhansl-Kessler profiles, used as a lightweight hypothesis generator.
# Correlation is not a calibrated probability and must not be presented as one.
_MAJOR_PROFILE = np.asarray(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
    dtype=np.float32,
)
_MINOR_PROFILE = np.asarray(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    dtype=np.float32,
)

_CHORD_INTERVALS = {
    "major": (0, 4, 7),
    "minor": (0, 3, 7),
    "diminished": (0, 3, 6),
    "augmented": (0, 4, 8),
    "sus2": (0, 2, 7),
    "sus4": (0, 5, 7),
    "dominant7": (0, 4, 7, 10),
    "major7": (0, 4, 7, 11),
    "minor7": (0, 3, 7, 10),
}


@dataclass(frozen=True)
class KeyCandidate:
    tonic: int
    mode: str
    score: float

    @property
    def name(self) -> str:
        suffix = " major" if self.mode == "major" else " minor"
        return PITCH_CLASS_NAMES[self.tonic] + suffix


@dataclass(frozen=True)
class ChordCandidate:
    root: int
    quality: str
    score: float

    @property
    def name(self) -> str:
        suffix = {
            "major": "", "minor": "m", "diminished": "dim",
            "augmented": "aug", "sus2": "sus2", "sus4": "sus4",
            "dominant7": "7", "major7": "maj7", "minor7": "m7",
        }[self.quality]
        return PITCH_CLASS_NAMES[self.root] + suffix


@dataclass(frozen=True)
class ChordSegment:
    start: float
    end: float
    chord: str
    root: int
    quality: str
    confidence: float
    margin: float
    bass_pitch_class: int | None
    inversion: str | None
    alternatives: tuple[str, ...]


@dataclass(frozen=True)
class MusicTheoryReport:
    key: str | None
    key_confidence: float
    key_margin: float
    key_alternatives: tuple[str, ...]
    chords: tuple[ChordSegment, ...]
    warnings: tuple[str, ...]


def _normalized_correlation(left: np.ndarray, right: np.ndarray) -> float:
    left = left - float(np.mean(left))
    right = right - float(np.mean(right))
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator <= 1e-9:
        return 0.0
    return float(np.dot(left, right) / denominator)


def estimate_key(chroma: np.ndarray) -> tuple[KeyCandidate, ...]:
    """Rank global major/minor key hypotheses from a 12xT chroma matrix."""
    values = np.asarray(chroma, dtype=np.float32)
    if values.ndim != 2 or values.shape[0] != 12:
        raise ValueError("chroma must have shape (12, frames)")
    if values.shape[1] == 0 or not np.all(np.isfinite(values)):
        return ()
    profile = np.mean(np.maximum(values, 0.0), axis=1)
    if float(np.linalg.norm(profile)) < 1e-7:
        return ()
    candidates: list[KeyCandidate] = []
    for tonic in range(12):
        candidates.append(KeyCandidate(
            tonic, "major",
            _normalized_correlation(profile, np.roll(_MAJOR_PROFILE, tonic)),
        ))
        candidates.append(KeyCandidate(
            tonic, "minor",
            _normalized_correlation(profile, np.roll(_MINOR_PROFILE, tonic)),
        ))
    return tuple(sorted(candidates, key=lambda item: item.score, reverse=True))


def _chord_templates() -> tuple[tuple[int, str, np.ndarray], ...]:
    templates = []
    for root in range(12):
        for quality, intervals in _CHORD_INTERVALS.items():
            vector = np.zeros(12, dtype=np.float32)
            vector[[(root + interval) % 12 for interval in intervals]] = 1.0
            vector /= np.linalg.norm(vector)
            templates.append((root, quality, vector))
    return tuple(templates)


_TEMPLATES = _chord_templates()


def _bass_at(notes, start: float, end: float) -> int | None:
    if not notes:
        return None
    bass_notes = [
        note for note in notes
        if note.pitch < 60 and note.start < end and note.end > start
    ]
    if not bass_notes:
        return None
    # Duration-weighted vote makes a fleeting low note less influential.
    weights = np.zeros(12, dtype=np.float32)
    for note in bass_notes:
        overlap = max(0.0, min(end, note.end) - max(start, note.start))
        # Use duration as the vote weight; Dettato MIDI does not expose calibrated confidence.
        weights[note.pitch % 12] += overlap
    if float(weights.max()) <= 0:
        return None
    return int(np.argmax(weights))


def _rank_chords(profile: np.ndarray, bass_pc: int | None) -> tuple[ChordCandidate, ...]:
    norm = float(np.linalg.norm(profile))
    if norm <= 1e-7:
        return ()
    ranked = []
    for root, quality, template in _TEMPLATES:
        score = float(np.dot(profile, template) / norm)
        # Bass evidence is a small tie-breaker, never enough to invent a chord.
        if bass_pc is not None:
            intervals = _CHORD_INTERVALS[quality]
            if bass_pc == root:
                score += 0.045
            elif (bass_pc - root) % 12 in intervals:
                score += 0.018
            else:
                score -= 0.025
        ranked.append(ChordCandidate(root, quality, score))
    return tuple(sorted(ranked, key=lambda item: item.score, reverse=True))


def analyze_chords(
    chroma: np.ndarray,
    sample_rate: int,
    *,
    hop_length: int = 512,
    window_seconds: float = 1.5,
    note_evidence=(),
    minimum_score: float = 0.58,
    minimum_margin: float = 0.025,
) -> tuple[ChordSegment, ...]:
    """Decode stable chord hypotheses; ambiguous windows are omitted, not guessed."""
    values = np.asarray(chroma, dtype=np.float32)
    if values.ndim != 2 or values.shape[0] != 12:
        raise ValueError("chroma must have shape (12, frames)")
    if sample_rate <= 0 or hop_length <= 0 or window_seconds <= 0:
        raise ValueError("sample_rate, hop_length and window_seconds must be positive")
    if values.shape[1] == 0:
        return ()
    frame_window = max(4, round(window_seconds * sample_rate / hop_length))
    segments: list[ChordSegment] = []
    notes = tuple(note_evidence)
    for begin in range(0, values.shape[1], frame_window):
        stop = min(values.shape[1], begin + frame_window)
        start_time = begin * hop_length / sample_rate
        end_time = stop * hop_length / sample_rate
        profile = np.mean(np.maximum(values[:, begin:stop], 0.0), axis=1)
        bass_pc = _bass_at(notes, start_time, end_time)
        ranked = _rank_chords(profile, bass_pc)
        if not ranked:
            continue
        best = ranked[0]
        runner_up = ranked[1].score
        margin = best.score - runner_up
        # Score is a normalized template fit, not a calibrated probability.
        if best.score < minimum_score or margin < minimum_margin:
            continue
        chord_tones = {(best.root + interval) % 12 for interval in _CHORD_INTERVALS[best.quality]}
        inversion = None
        if bass_pc is not None and bass_pc in chord_tones:
            chord_intervals = tuple(_CHORD_INTERVALS[best.quality])
            bass_interval = (bass_pc - best.root) % 12
            if bass_interval != 0 and bass_interval in chord_intervals:
                inversion = {
                    3: "first", 4: "first", 2: "first", 5: "first",
                    6: "second", 7: "second", 8: "second",
                    10: "third", 11: "third",
                }.get(bass_interval, "inversion")
        alternatives = tuple(item.name for item in ranked[1:4])
        candidate = ChordSegment(
            start=start_time,
            end=max(end_time, start_time + 0.08),
            chord=best.name,
            root=best.root,
            quality=best.quality,
            confidence=float(np.clip(best.score, 0.0, 1.0)),
            margin=float(max(0.0, margin)),
            bass_pitch_class=bass_pc,
            inversion=inversion,
            alternatives=alternatives,
        )
        if segments and segments[-1].chord == candidate.chord and segments[-1].inversion == candidate.inversion:
            previous = segments[-1]
            segments[-1] = ChordSegment(
                previous.start, candidate.end, previous.chord, previous.root,
                previous.quality, min(previous.confidence, candidate.confidence),
                min(previous.margin, candidate.margin), candidate.bass_pitch_class,
                candidate.inversion, candidate.alternatives,
            )
        else:
            segments.append(candidate)
    return tuple(segments)


def analyze_music_theory(
    samples: np.ndarray,
    sample_rate: int,
    *,
    note_evidence=(),
    hop_length: int = 512,
    window_seconds: float = 1.5,
) -> MusicTheoryReport:
    """Produce explainable global key and chord hypotheses for an audio signal."""
    audio = np.asarray(samples, dtype=np.float32)
    if audio.ndim != 1:
        raise ValueError("samples must be mono")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if audio.size < int(sample_rate * 0.5) or float(np.max(np.abs(audio), initial=0.0)) < 1e-7:
        return MusicTheoryReport(None, 0.0, 0.0, (), (), ("Không đủ tín hiệu hòa âm để xác định giọng hoặc hợp âm.",))
    chroma = librosa.feature.chroma_cqt(
        y=audio, sr=sample_rate, hop_length=hop_length
    )
    keys = estimate_key(chroma)
    chords = analyze_chords(
        chroma, sample_rate, hop_length=hop_length,
        window_seconds=window_seconds, note_evidence=note_evidence
    )
    warnings: list[str] = []
    key_name = None
    confidence = 0.0
    margin = 0.0
    alternatives: tuple[str, ...] = ()
    if keys:
        best = keys[0]
        margin = max(0.0, best.score - keys[1].score)
        # Correlation is not a probability; thresholds are deliberately cautious.
        confidence = float(np.clip((best.score + 1.0) / 2.0, 0.0, 1.0))
        alternatives = tuple(candidate.name for candidate in keys[1:4])
        if best.score >= 0.18 and margin >= 0.035:
            key_name = best.name
        else:
            warnings.append("Giọng nhạc chưa rõ; có thể bài chuyển giọng, dùng mode khác hoặc hòa âm quá mơ hồ.")
    if not chords:
        warnings.append("Không có đoạn hợp âm nào vượt ngưỡng bằng chứng; không tự tạo hợp âm.")
    return MusicTheoryReport(
        key_name, confidence, margin, alternatives, chords, tuple(warnings)
    )
