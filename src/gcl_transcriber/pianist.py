"""Pianist-minded musical reduction and piano arrangement.

This deterministic layer does not pretend to transcribe audio. It turns
probabilistic note/chord evidence from transcription backends into a playable,
musically prioritized piano sketch.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import pretty_midi


@dataclass(frozen=True)
class EvidenceContribution:
    """One model/stem's traceable observation supporting a fused note."""

    source: str
    pitch: int
    start: float
    end: float
    confidence: float
    salience: float
    velocity: int


@dataclass(frozen=True)
class NoteEvidence:
    pitch: int
    start: float
    end: float
    confidence: float = 1.0
    velocity: int = 80
    salience: float = 1.0
    provenance: tuple[EvidenceContribution, ...] = ()


@dataclass(frozen=True)
class ChordEvidence:
    start: float
    end: float
    root: int
    quality: str = "major"
    confidence: float = 1.0


@dataclass(frozen=True)
class ArrangementOptions:
    level: str = "balanced"
    tempo_bpm: float = 100.0
    beats_per_bar: int = 4
    accompaniment: str = "broken"
    melody_program: int = 0
    accompaniment_program: int = 0
    articulation: str = "crisp"
    max_notes_per_onset: int | None = None


@dataclass(frozen=True)
class ReductionReport:
    input_notes: int
    kept_notes: int
    removed_low_value: int
    removed_duplicates: int
    removed_density: int = 0


_INTERVALS = {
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


def _validate_note(note: NoteEvidence) -> None:
    if not 0 <= note.pitch <= 127:
        raise ValueError(f"Invalid MIDI pitch: {note.pitch}")
    if note.start < 0 or note.end <= note.start:
        raise ValueError(f"Invalid note interval: {note.start}..{note.end}")
    if not 0.0 <= note.confidence <= 1.0:
        raise ValueError("confidence must be between 0 and 1")
    if not 1 <= note.velocity <= 127:
        raise ValueError("velocity must be between 1 and 127")


def reduce_to_musical_essentials(
    notes: Iterable[NoteEvidence],
    *,
    level: str = "balanced",
    min_confidence: float = 0.35,
) -> tuple[list[NoteEvidence], ReductionReport]:
    """Keep salient notes and merge near-identical detections across model stems.

    Levels trade density for simplicity. Duplicate same-pitch events retain the
    strongest dynamics while combining their supported time boundaries.
    """
    limits = {"simple": 0.48, "balanced": 0.30, "performance": 0.18}
    if level not in limits:
        raise ValueError("level must be simple, balanced, or performance")
    if not 0.0 <= min_confidence <= 1.0:
        raise ValueError("min_confidence must be between 0 and 1")

    source = list(notes)
    for note in source:
        _validate_note(note)

    candidates = [
        note for note in source
        if note.confidence >= min_confidence and note.salience >= limits[level]
    ]
    candidates.sort(
        key=lambda n: (n.start, -(n.confidence * n.salience), -n.end)
    )

    kept: list[NoteEvidence] = []
    duplicates = 0
    for note in candidates:
        duplicate_index = next(
            (
                i for i, old in enumerate(kept)
                if old.pitch == note.pitch
                and abs(old.start - note.start) <= 0.045
                and abs(old.end - note.end) <= 0.12
            ),
            None,
        )
        if duplicate_index is None:
            kept.append(note)
        else:
            duplicates += 1
            old = kept[duplicate_index]
            # Duplicate detections from separate model stems often have
            # slightly different note boundaries. Preserve the full supported
            # interval instead of discarding the longer/shorter edge.
            stronger = (
                note if note.confidence * note.salience
                > old.confidence * old.salience else old
            )
            kept[duplicate_index] = NoteEvidence(
                pitch=old.pitch,
                start=min(old.start, note.start),
                end=max(old.end, note.end),
                confidence=max(old.confidence, note.confidence),
                velocity=stronger.velocity,
                salience=max(old.salience, note.salience),
                provenance=tuple(dict.fromkeys(old.provenance + note.provenance)),
            )

    kept.sort(key=lambda n: (n.start, n.pitch))
    density_limits = {"simple": 5, "balanced": 7, "performance": 10}
    max_per_onset = density_limits[level]
    before_density = len(kept)
    kept = _apply_onset_density_budget(kept, max_per_onset)
    return kept, ReductionReport(
        input_notes=len(source),
        kept_notes=len(kept),
        removed_low_value=len(source) - len(candidates),
        removed_duplicates=duplicates,
        removed_density=before_density - len(kept),
    )


def _apply_onset_density_budget(
    notes: Sequence[NoteEvidence],
    maximum: int,
    *,
    onset_tolerance: float = 0.055,
) -> list[NoteEvidence]:
    """Trim only overloaded onset clusters, protecting one bass and lead anchor.

    Notes at different onsets are never collapsed into a single density bucket.
    Within an overloaded chord cluster, the strongest evidence survives after
    reserving the lowest bass and the strongest plausible upper-voice anchor.
    """
    if maximum < 2:
        raise ValueError("maximum must be at least 2")
    ordered = sorted(notes, key=lambda item: (item.start, item.pitch))
    groups: list[list[NoteEvidence]] = []
    for note in ordered:
        if not groups or note.start - groups[-1][0].start > onset_tolerance:
            groups.append([note])
        else:
            groups[-1].append(note)

    result: list[NoteEvidence] = []
    for group in groups:
        if len(group) <= maximum:
            result.extend(group)
            continue
        protected: list[NoteEvidence] = []
        bass = [note for note in group if note.pitch < 55]
        lead = [note for note in group if 55 <= note.pitch <= 88]
        if bass:
            protected.append(min(bass, key=lambda item: item.pitch))
        if lead:
            strongest_lead = max(
                lead, key=lambda item: item.confidence * item.salience
            )
            if strongest_lead not in protected:
                protected.append(strongest_lead)
        ranked = sorted(
            (note for note in group if note not in protected),
            key=lambda item: (
                item.confidence * item.salience,
                item.end - item.start,
                item.pitch,
            ),
            reverse=True,
        )
        result.extend(protected + ranked[: max(0, maximum - len(protected))])
    return sorted(result, key=lambda item: (item.start, item.pitch))



def select_melodic_line(
    notes: Sequence[NoteEvidence],
    *,
    minimum_pitch: int = 55,
    maximum_pitch: int = 88,
    onset_tolerance: float = 0.085,
) -> list[NoteEvidence]:
    """Select a coherent melodic path from polyphonic note evidence.

    Simultaneous onsets form candidate groups. A Viterbi-style dynamic program
    scores complete paths rather than greedily selecting the loudest/highest
    note at each onset. Evidence remains the primary signal; register is only a
    weak prior, and large leaps are penalized rather than forbidden so genuine
    octave jumps and phrase changes remain possible.
    """
    if not notes:
        return []
    if not 0 <= minimum_pitch <= maximum_pitch <= 127:
        raise ValueError("Invalid melodic pitch range")
    if onset_tolerance < 0:
        raise ValueError("onset_tolerance must not be negative")

    candidates = sorted(
        (
            note for note in notes
            if minimum_pitch <= note.pitch <= maximum_pitch
            and note.end > note.start
        ),
        key=lambda note: (note.start, note.pitch),
    )
    if not candidates:
        return []

    groups: list[list[NoteEvidence]] = []
    for note in candidates:
        if not groups or note.start - groups[-1][0].start > onset_tolerance:
            groups.append([note])
        else:
            groups[-1].append(note)

    def evidence_score(note: NoteEvidence) -> float:
        register = max(0.0, 1.0 - abs(note.pitch - 72) / 36.0)
        duration = min(1.0, (note.end - note.start) / 0.45)
        return (
            0.48 * note.confidence
            + 0.34 * note.salience
            + 0.10 * register
            + 0.08 * duration
        )

    def transition_score(previous: NoteEvidence, current: NoteEvidence) -> float:
        interval = abs(current.pitch - previous.pitch)
        elapsed = max(0.08, current.start - previous.start)
        # A step or modest leap is common in a melodic line. Permit wider
        # leaps at longer rhythmic intervals; never hard-reject octave jumps.
        expected_span = min(24.0, 7.0 + 6.0 * elapsed)
        excess = max(0.0, interval - expected_span)
        if interval <= 4:
            contour = 0.12
        elif interval <= 9:
            contour = 0.05
        elif interval <= 12:
            contour = 0.0
        else:
            contour = -min(0.42, 0.035 * (interval - 12))
        return contour - min(0.30, 0.018 * excess)

    # Dynamic programming over all candidates in each onset group.
    path_scores: list[list[float]] = [
        [evidence_score(note) for note in groups[0]]
    ]
    backpointers: list[list[int]] = [[-1] * len(groups[0])]
    for group_index in range(1, len(groups)):
        previous_group = groups[group_index - 1]
        current_group = groups[group_index]
        current_scores: list[float] = []
        current_backpointers: list[int] = []
        for note in current_group:
            options = [
                (
                    path_scores[-1][previous_index]
                    + transition_score(previous_note, note)
                    + evidence_score(note),
                    previous_index,
                )
                for previous_index, previous_note in enumerate(previous_group)
            ]
            best_score, best_previous = max(options, key=lambda item: item[0])
            current_scores.append(best_score)
            current_backpointers.append(best_previous)
        path_scores.append(current_scores)
        backpointers.append(current_backpointers)

    selected_indices = [0] * len(groups)
    selected_indices[-1] = max(
        range(len(path_scores[-1])),
        key=lambda index: path_scores[-1][index],
    )
    for group_index in range(len(groups) - 1, 0, -1):
        selected_indices[group_index - 1] = backpointers[group_index][
            selected_indices[group_index]
        ]

    return [
        group[selected_index]
        for group, selected_index in zip(groups, selected_indices, strict=True)
    ]

def _voicing(root: int, quality: str, center: int = 60) -> list[int]:
    if quality not in _INTERVALS:
        quality = "major"
    root_pc = root % 12
    base = center + ((root_pc - center) % 12)
    if base > center + 6:
        base -= 12
    return [base + interval for interval in _INTERVALS[quality]]



def refine_note_articulation(
    notes: Sequence[NoteEvidence],
    *,
    mode: str = "crisp",
    beat_seconds: float = 0.5,
) -> list[NoteEvidence]:
    """Estimate a cleaner MIDI gate without confusing reverb with note sustain.

    The pass never extends a detected note. Repeated pitches are released just
    before their next attack; the selected profile then removes a restrained
    acoustic tail. Pedal events remain separate MIDI controls.
    """
    if mode not in {"crisp", "balanced", "legato"}:
        raise ValueError("mode must be crisp, balanced, or legato")
    if beat_seconds <= 0:
        raise ValueError("beat_seconds must be positive")
    by_pitch: dict[int, list[NoteEvidence]] = {}
    for note in notes:
        by_pitch.setdefault(note.pitch, []).append(note)

    refined: list[NoteEvidence] = []
    for pitch_notes in by_pitch.values():
        ordered = sorted(pitch_notes, key=lambda item: (item.start, item.end))
        for index, note in enumerate(ordered):
            end = note.end
            if index + 1 < len(ordered):
                following = ordered[index + 1]
                if following.start < end:
                    release_gap = max(0.012, min(0.025, beat_seconds * 0.04))
                    candidate_end = following.start - release_gap
                    if candidate_end >= note.start + 0.045:
                        end = min(end, candidate_end)
            duration = end - note.start
            if mode == "crisp":
                tail = min(0.045, beat_seconds * 0.08, duration * 0.12)
            elif mode == "balanced":
                tail = min(0.022, beat_seconds * 0.04, duration * 0.06)
            else:
                tail = 0.0
            if duration - tail >= 0.045:
                end -= tail
            refined.append(
                NoteEvidence(
                    pitch=note.pitch,
                    start=note.start,
                    end=max(note.start + 0.045, end),
                    confidence=note.confidence,
                    velocity=note.velocity,
                    salience=note.salience,
                    provenance=note.provenance,
                )
            )
    return sorted(refined, key=lambda item: (item.start, item.pitch))


def _expressive_velocity(
    velocity: int, start: float, beat_seconds: float, beats_per_bar: int
) -> int:
    """Apply restrained metrical accents while preserving source dynamics."""
    beat_position = start / beat_seconds
    beat_index = round(beat_position)
    phase_error = abs(beat_position - beat_index)
    if phase_error > 0.22:
        adjustment = -2
    elif beat_index % beats_per_bar == 0:
        adjustment = 6
    elif beat_index % beats_per_bar == 2:
        adjustment = 3
    else:
        adjustment = 0
    return max(1, min(127, velocity + adjustment))

def arrange_as_piano(
    melody: Sequence[NoteEvidence],
    chords: Sequence[ChordEvidence] = (),
    *,
    options: ArrangementOptions | None = None,
) -> pretty_midi.PrettyMIDI:
    """Create a two-hand piano arrangement from selected melody and chord evidence.

    Chord evidence is optional. When absent, the function deliberately avoids
    inventing harmony and exports a melody-only piano sketch.
    """
    settings = options or ArrangementOptions()
    if not 20 <= settings.tempo_bpm <= 300:
        raise ValueError("tempo_bpm must be between 20 and 300")
    if settings.beats_per_bar not in (3, 4, 5, 6, 7, 8, 9, 12):
        raise ValueError("Unsupported beats_per_bar")
    if settings.level not in ("simple", "balanced", "performance"):
        raise ValueError("level must be simple, balanced, or performance")
    if settings.accompaniment not in ("block", "broken"):
        raise ValueError("accompaniment must be block or broken")
    if settings.articulation not in {"crisp", "balanced", "legato"}:
        raise ValueError("articulation must be crisp, balanced, or legato")
    if settings.max_notes_per_onset is not None and settings.max_notes_per_onset < 2:
        raise ValueError("max_notes_per_onset must be at least 2")

    for note in melody:
        _validate_note(note)
    for chord in chords:
        if chord.start < 0 or chord.end <= chord.start:
            raise ValueError("Invalid chord interval")
        if not 0 <= chord.root <= 11 or not 0 <= chord.confidence <= 1:
            raise ValueError("Chord root must be pitch class 0..11 and confidence 0..1")

    midi = pretty_midi.PrettyMIDI(initial_tempo=settings.tempo_bpm)
    right = pretty_midi.Instrument(
        program=settings.melody_program, name="Piano - Right Hand / Melody"
    )
    left = pretty_midi.Instrument(
        program=settings.accompaniment_program, name="Piano - Left Hand / Source"
    )
    inferred = pretty_midi.Instrument(
        program=settings.accompaniment_program, name="Piano - Inferred Harmony"
    )

    beat = 60.0 / settings.tempo_bpm
    articulated_melody = refine_note_articulation(
        melody, mode=settings.articulation, beat_seconds=beat
    )
    if settings.max_notes_per_onset is not None:
        articulated_melody = _apply_onset_density_budget(
            articulated_melody, settings.max_notes_per_onset
        )

    # Keep low-register source notes in the left hand; the right hand carries
    # the upper melodic line. This is a register-based first arrangement pass.
    for note in sorted(articulated_melody, key=lambda n: (n.start, n.pitch)):
        target = left if note.pitch < 55 else right
        target.notes.append(
            pretty_midi.Note(
                velocity=_expressive_velocity(
                    note.velocity, note.start, beat, settings.beats_per_bar
                ),
                pitch=note.pitch,
                start=note.start,
                end=note.end,
            )
        )

    for chord in sorted(chords, key=lambda c: c.start):
        if chord.confidence < 0.4:
            continue
        tones = _voicing(chord.root, chord.quality, center=48)
        bass_pitch = max(36, min(52, tones[0] - 12))
        if settings.accompaniment == "block" or settings.level == "simple":
            inferred.notes.append(
                pretty_midi.Note(velocity=66, pitch=bass_pitch,
                                 start=chord.start, end=min(chord.end, chord.start + beat * 1.8))
            )
            for pitch in tones:
                inferred.notes.append(
                    pretty_midi.Note(velocity=54, pitch=pitch,
                                     start=chord.start, end=min(chord.end, chord.start + beat * 1.6))
                )
        else:
            step = beat * (0.5 if settings.level == "performance" else 1.0)
            cursor = chord.start
            index = 0
            pattern = [bass_pitch, *tones]
            while cursor < chord.end - 0.03:
                pitch = pattern[index % len(pattern)]
                duration = min(step * 0.88, chord.end - cursor)
                velocity = 64 if index % len(pattern) == 0 else 49
                inferred.notes.append(
                    pretty_midi.Note(velocity=velocity, pitch=pitch,
                                     start=cursor, end=cursor + duration)
                )
                cursor += step
                index += 1

    right.notes.sort(key=lambda n: (n.start, n.pitch))
    left.notes.sort(key=lambda n: (n.start, n.pitch))
    inferred.notes.sort(key=lambda n: (n.start, n.pitch))
    midi.instruments.extend([right, left])
    if inferred.notes:
        midi.instruments.append(inferred)
    return midi
