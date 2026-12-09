"""Phrase segmentation and transposition-invariant motif hypotheses.

These are descriptive musical hypotheses from detected note events, not
ground-truth form labels. They never modify or discard transcription notes.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from collections.abc import Iterable


@dataclass(frozen=True)
class PhraseSegment:
    index: int
    start: float
    end: float
    note_count: int
    pitches: tuple[int, ...]
    intervals: tuple[int, ...]


@dataclass(frozen=True)
class MotifOccurrence:
    phrase_index: int
    start: float
    end: float
    first_pitch: int


@dataclass(frozen=True)
class MotifGroup:
    intervals: tuple[int, ...]
    rhythm_shape: tuple[float, ...]
    occurrences: tuple[MotifOccurrence, ...]


@dataclass(frozen=True)
class PhraseAnalysisReport:
    phrases: tuple[PhraseSegment, ...]
    motifs: tuple[MotifGroup, ...]
    warnings: tuple[str, ...]


def _upper_voice_events(notes: Iterable) -> list:
    """Collapse near-simultaneous chords to one upper-voice contour event."""
    ordered = sorted(
        (note for note in notes if note.end > note.start),
        key=lambda note: (float(note.start), int(note.pitch)),
    )
    clusters: list[list] = []
    for note in ordered:
        if not clusters or float(note.start) - float(clusters[-1][0].start) > 0.055:
            clusters.append([note])
        else:
            clusters[-1].append(note)
    events = []
    for cluster in clusters:
        # Upper-register contour is useful for melodic shape; confidence and
        # salience break ties without allowing a weaker lower chord tone to win.
        events.append(max(
            cluster,
            key=lambda note: (
                int(note.pitch),
                float(getattr(note, "confidence", 0.5))
                * float(getattr(note, "salience", 0.5)),
            ),
        ))
    return events


def _phrase_segments(events: list, minimum_gap_seconds: float) -> tuple[PhraseSegment, ...]:
    if not events:
        return ()
    intervals = [
        float(right.start) - float(left.start)
        for left, right in pairwise(events)
        if 0.045 < float(right.start) - float(left.start) < 3.0
    ]
    median_ioi = sorted(intervals)[len(intervals) // 2] if intervals else 0.25
    gap_limit = max(minimum_gap_seconds, median_ioi * 2.75)
    groups: list[list] = [[]]
    for event in events:
        if groups[-1] and float(event.start) - float(groups[-1][-1].start) > gap_limit:
            groups.append([])
        groups[-1].append(event)

    phrases = []
    for index, group in enumerate(groups):
        pitches = tuple(int(note.pitch) for note in group)
        phrase_intervals = tuple(
            right - left for left, right in pairwise(pitches)
        )
        phrases.append(PhraseSegment(
            index=index,
            start=float(group[0].start),
            end=max(float(note.end) for note in group),
            note_count=len(group),
            pitches=pitches,
            intervals=phrase_intervals,
        ))
    return tuple(phrases)


def _motif_groups(
    phrases: tuple[PhraseSegment, ...],
    events: list,
    window_notes: int,
) -> tuple[MotifGroup, ...]:
    by_phrase: dict[int, list] = {phrase.index: [] for phrase in phrases}
    phrase_starts = [phrase.start for phrase in phrases]
    for event in events:
        event_time = float(event.start)
        phrase_index = 0
        for index, phrase_start in enumerate(phrase_starts):
            if phrase_start <= event_time:
                phrase_index = index
            else:
                break
        by_phrase[phrase_index].append(event)

    grouped: dict[tuple[tuple[int, ...], tuple[float, ...]], list[MotifOccurrence]] = {}
    for phrase in phrases:
        notes = by_phrase[phrase.index]
        if len(notes) < window_notes:
            continue
        for offset in range(len(notes) - window_notes + 1):
            window = notes[offset:offset + window_notes]
            pitches = [int(note.pitch) for note in window]
            onsets = [float(note.start) for note in window]
            iois = [
                max(0.001, right - left)
                for left, right in pairwise(onsets)
            ]
            median_ioi = sorted(iois)[len(iois) // 2]
            intervals = tuple(
                right - left for left, right in pairwise(pitches)
            )
            # Coarse ratios tolerate expressive timing while retaining rhythm shape.
            rhythm = tuple(round(value / median_ioi * 2.0) / 2.0 for value in iois)
            signature = (intervals, rhythm)
            occurrence = MotifOccurrence(
                phrase_index=phrase.index,
                start=onsets[0],
                end=float(window[-1].end),
                first_pitch=pitches[0],
            )
            grouped.setdefault(signature, []).append(occurrence)

    result = []
    for (intervals, rhythm), occurrences in grouped.items():
        # Overlapping windows are not independent repetitions.
        distinct = []
        for occurrence in sorted(occurrences, key=lambda item: item.start):
            if not distinct or occurrence.start >= distinct[-1].end - 0.04:
                distinct.append(occurrence)
        if len(distinct) >= 2:
            result.append(MotifGroup(intervals, rhythm, tuple(distinct)))
    return tuple(sorted(result, key=lambda item: (-len(item.occurrences), item.intervals)))


def analyze_phrases(
    note_evidence: Iterable,
    *,
    minimum_gap_seconds: float = 0.65,
    motif_window_notes: int = 4,
) -> PhraseAnalysisReport:
    """Find upper-voice phrases and repeated interval/rhythm motif candidates."""
    if minimum_gap_seconds <= 0:
        raise ValueError("minimum_gap_seconds must be positive")
    if motif_window_notes < 3:
        raise ValueError("motif_window_notes must be at least 3")
    events = _upper_voice_events(note_evidence)
    phrases = _phrase_segments(events, minimum_gap_seconds)
    motifs = _motif_groups(phrases, events, motif_window_notes)
    warnings = []
    if not phrases:
        warnings.append("Chưa có đủ nốt hợp lệ để phân đoạn câu nhạc.")
    if phrases and not motifs:
        warnings.append("Chưa tìm thấy motif lặp đủ rõ; không tự suy diễn cấu trúc bài.")
    return PhraseAnalysisReport(phrases, motifs, tuple(warnings))
