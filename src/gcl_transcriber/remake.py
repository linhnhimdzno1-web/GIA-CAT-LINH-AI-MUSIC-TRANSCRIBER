"""Musical quality gates for AI-generated remake candidates."""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Literal

RemakeProfile = Literal["faithful", "clean_vocal"]


@dataclass(frozen=True)
class MusicFingerprint:
    """Compact, model-agnostic summary from the audio analysis front-end."""

    duration_seconds: float
    tempo_bpm: float
    key_pc: int | None
    chroma_profile: tuple[float, ...]
    section_boundaries: tuple[float, ...] = ()
    lead_vocal_activity: float = 0.0
    # Consecutive semitone intervals from the dominant lead-melody contour.
    # None means the analyzer could not obtain reliable melody evidence.
    lead_melody_intervals: tuple[int, ...] | None = None

    def __post_init__(self) -> None:
        if self.duration_seconds <= 0 or self.tempo_bpm <= 0:
            raise ValueError("duration and tempo must be positive")
        if self.key_pc is not None and not 0 <= self.key_pc <= 11:
            raise ValueError("key_pc must be in the range 0..11")
        if len(self.chroma_profile) != 12:
            raise ValueError("chroma_profile must contain 12 pitch-class values")
        if any(value < 0 for value in self.chroma_profile):
            raise ValueError("chroma_profile values must be non-negative")
        if any(not 0 <= point <= self.duration_seconds for point in self.section_boundaries):
            raise ValueError("section boundaries must fall within the audio duration")
        if any(a >= b for a, b in zip(self.section_boundaries, self.section_boundaries[1:])):
            raise ValueError("section boundaries must be strictly increasing")
        if not 0 <= self.lead_vocal_activity <= 1:
            raise ValueError("lead_vocal_activity must be between 0 and 1")
        if self.lead_melody_intervals is not None and any(
            not -24 <= interval <= 24 for interval in self.lead_melody_intervals
        ):
            raise ValueError("lead melody intervals must be between -24 and 24 semitones")


@dataclass(frozen=True)
class RemakeAssessment:
    accepted: bool
    profile: RemakeProfile
    score: float
    duration_ratio: float
    tempo_deviation: float
    chroma_similarity: float
    section_count_match: bool
    section_alignment_similarity: float
    lead_melody_similarity: float | None
    key_match: bool | None
    vocal_activity_ratio: float
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class _Thresholds:
    duration_tolerance: float
    tempo_tolerance: float
    chroma_minimum: float
    vocal_ratio_minimum: float
    section_alignment_tolerance: float
    melody_minimum: float


_THRESHOLDS = {
    "faithful": _Thresholds(0.08, 0.03, 0.82, 0.65, 0.035, 0.82),
    "clean_vocal": _Thresholds(0.12, 0.05, 0.72, 0.45, 0.07, 0.70),
}


def _cosine_similarity(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return max(0.0, min(1.0, dot / (left_norm * right_norm)))


def _activity_ratio(source: float, candidate: float) -> float:
    if source == 0:
        return 1.0 if candidate == 0 else 0.0
    return candidate / source


def _section_alignment_similarity(
    source: MusicFingerprint,
    candidate: MusicFingerprint,
) -> float:
    left = tuple(point / source.duration_seconds for point in source.section_boundaries)
    right = tuple(point / candidate.duration_seconds for point in candidate.section_boundaries)
    if len(left) != len(right):
        return 0.0
    if not left:
        return 1.0
    mean_drift = sum(abs(a - b) for a, b in zip(left, right, strict=True)) / len(left)
    return max(0.0, 1.0 - mean_drift)


def _melody_similarity(
    source: tuple[int, ...],
    candidate: tuple[int, ...],
) -> float:
    """Normalized edit similarity; insertions/deletions and interval errors cost points."""
    if not source and not candidate:
        return 1.0
    if not source or not candidate:
        return 0.0

    previous = [float(index) for index in range(len(candidate) + 1)]
    for row, source_interval in enumerate(source, start=1):
        current = [float(row)]
        for column, candidate_interval in enumerate(candidate, start=1):
            substitution = abs(source_interval - candidate_interval) / 12.0
            current.append(
                min(
                    previous[column] + 1.0,
                    current[column - 1] + 1.0,
                    previous[column - 1] + substitution,
                )
            )
        previous = current
    return max(0.0, 1.0 - previous[-1] / max(len(source), len(candidate)))


def assess_remake(
    source: MusicFingerprint,
    candidate: MusicFingerprint,
    profile: RemakeProfile = "faithful",
) -> RemakeAssessment:
    """Conservatively gate a remake; a pass is not proof of musical quality."""
    if profile not in _THRESHOLDS:
        raise ValueError(f"Unsupported remake profile: {profile}")
    limits = _THRESHOLDS[profile]
    duration_ratio = candidate.duration_seconds / source.duration_seconds
    tempo_deviation = abs(candidate.tempo_bpm / source.tempo_bpm - 1.0)
    chroma_similarity = _cosine_similarity(source.chroma_profile, candidate.chroma_profile)
    section_match = len(source.section_boundaries) == len(candidate.section_boundaries)
    section_similarity = _section_alignment_similarity(source, candidate)
    key_match = None if source.key_pc is None or candidate.key_pc is None else source.key_pc == candidate.key_pc
    vocal_ratio = _activity_ratio(source.lead_vocal_activity, candidate.lead_vocal_activity)

    melody_similarity: float | None = None
    melody_available = source.lead_melody_intervals is not None
    candidate_melody_available = candidate.lead_melody_intervals is not None
    if melody_available and candidate_melody_available:
        melody_similarity = _melody_similarity(
            source.lead_melody_intervals or (),
            candidate.lead_melody_intervals or (),
        )

    reasons: list[str] = []
    if abs(duration_ratio - 1.0) > limits.duration_tolerance:
        reasons.append("duration drift exceeds profile tolerance")
    if tempo_deviation > limits.tempo_tolerance:
        reasons.append("tempo drift exceeds profile tolerance")
    if chroma_similarity < limits.chroma_minimum:
        reasons.append("harmonic/chroma identity is too different")
    if not section_match:
        reasons.append("section boundary count changed")
    elif section_similarity < 1.0 - limits.section_alignment_tolerance:
        reasons.append("section boundaries drifted from the source")
    if key_match is False:
        reasons.append("estimated musical key changed")
    if vocal_ratio < limits.vocal_ratio_minimum:
        reasons.append("lead-vocal activity is too weak")
    if not melody_available or not candidate_melody_available:
        reasons.append("source and candidate lead-melody contours are both required")
    elif melody_similarity is not None and melody_similarity < limits.melody_minimum:
        reasons.append("lead-melody interval contour changed")

    score = (
        0.16 * max(0.0, 1.0 - abs(duration_ratio - 1.0) / limits.duration_tolerance)
        + 0.16 * max(0.0, 1.0 - tempo_deviation / limits.tempo_tolerance)
        + 0.24 * chroma_similarity
        + 0.12 * section_similarity
        + 0.10 * float(key_match is not False)
        + 0.04 * min(1.0, vocal_ratio)
        + 0.18 * (melody_similarity if melody_similarity is not None else 0.5)
    )
    return RemakeAssessment(
        accepted=not reasons,
        profile=profile,
        score=round(score, 4),
        duration_ratio=round(duration_ratio, 4),
        tempo_deviation=round(tempo_deviation, 4),
        chroma_similarity=round(chroma_similarity, 4),
        section_count_match=section_match,
        section_alignment_similarity=round(section_similarity, 4),
        lead_melody_similarity=(
            None if melody_similarity is None else round(melody_similarity, 4)
        ),
        key_match=key_match,
        vocal_activity_ratio=round(vocal_ratio, 4),
        reasons=tuple(reasons),
    )
