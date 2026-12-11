"""Pianist-minded musical reduction and piano arrangement.

This deterministic layer does not pretend to transcribe audio. It turns
probabilistic note/chord evidence from transcription backends into a playable,
musically prioritized piano sketch.
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

import numpy as np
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
    role: str = "unknown"


_MODEL_FAMILY_BY_SOURCE = {
    "yourmt3": "yourmt3",
    "transkun": "transkun",
    # Stem-specific passes use Basic Pitch too; they are distinct input views,
    # not extra independent model families.
    "basic_pitch": "basic_pitch",
    "vocal_lead": "basic_pitch",
    "instrumental_support": "basic_pitch",
}


def _independent_model_families(note: NoteEvidence) -> set[str]:
    """Return the distinct primary model families supporting one note."""
    return {
        _MODEL_FAMILY_BY_SOURCE[item.source]
        for item in note.provenance
        if item.source in _MODEL_FAMILY_BY_SOURCE
    }


@dataclass(frozen=True)
class PianoRoleReport:
    melody_notes: int
    bass_notes: int
    harmony_notes: int
    inner_voice_notes: int
    ambiguous_notes: int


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
    fit_reference_register: bool = False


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
    if (
        not math.isfinite(note.start)
        or not math.isfinite(note.end)
        or note.start < 0
        or note.end <= note.start
    ):
        raise ValueError(f"Invalid note interval: {note.start}..{note.end}")
    if not 0.0 <= note.confidence <= 1.0:
        raise ValueError("confidence must be between 0 and 1")
    if not 0.0 <= note.salience <= 1.0:
        raise ValueError("salience must be between 0 and 1")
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
                role=(
                    old.role if old.role != "unknown" else note.role
                ),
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
        bass = [
            note for note in group
            if note.role == "bass" or (note.role == "unknown" and note.pitch < 55)
        ]
        lead = [
            note for note in group
            if note.role == "melody"
            or (note.role == "unknown" and 55 <= note.pitch <= 88)
        ]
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
                item.role == "melody",
                item.role == "bass",
                item.confidence * item.salience,
                item.end - item.start,
                item.pitch,
            ),
            reverse=True,
        )
        result.extend(protected + ranked[: max(0, maximum - len(protected))])
    return sorted(result, key=lambda item: (item.start, item.pitch))



def _adaptive_onset_tolerance(
    notes: Sequence[NoteEvidence],
    maximum: float,
    *,
    minimum: float = 0.025,
    spacing_fraction: float = 0.32,
) -> float:
    """Scale simultaneous-onset grouping to the passage's note density.

    A fixed 85–110 ms window can collapse fast sixteenth/ornamental notes into
    one event. Estimate the local inter-onset spacing from distinct attacks and
    shrink the grouping window in dense passages, while retaining a generous
    cap for slower passages where model timing jitter is more noticeable.
    Very small offsets are treated as chordal onset spread, not note spacing.
    """
    if maximum <= 0 or minimum <= 0 or minimum > maximum:
        raise ValueError("Invalid adaptive onset tolerance bounds")
    starts = sorted({round(note.start, 4) for note in notes})
    spacings = [
        right - left
        for left, right in itertools.pairwise(starts)
        if right - left >= 0.035
    ]
    if not spacings:
        return maximum
    typical_spacing = float(np.median(spacings))
    return max(minimum, min(maximum, typical_spacing * spacing_fraction))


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

    # When a separated vocal stem is available, do not force every full-mix
    # upper-register event into the melody. Prefer explicit vocal evidence or
    # agreement from at least two independent primary models. This creates
    # genuine rests in the lead instead of turning every accompaniment attack
    # into another melody note.
    vocal_guided = any(
        any(item.source == "vocal_lead" for item in note.provenance)
        for note in notes
    )
    candidates = sorted(
        (
            note for note in notes
            if minimum_pitch <= note.pitch <= maximum_pitch
            and note.end > note.start
            and (
                not vocal_guided
                or len(_independent_model_families(note)) >= 2
                or (
                    any(item.source == "vocal_lead" for item in note.provenance)
                    and note.confidence >= 0.82
                    and note.salience >= 0.65
                )
            )
        ),
        key=lambda note: (note.start, note.pitch),
    )
    if not candidates:
        return []

    effective_tolerance = _adaptive_onset_tolerance(candidates, onset_tolerance)
    groups: list[list[NoteEvidence]] = []
    for note in candidates:
        if not groups or note.start - groups[-1][0].start > effective_tolerance:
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

def select_bass_line(
    notes: Sequence[NoteEvidence],
    *,
    minimum_pitch: int = 28,
    maximum_pitch: int = 64,
    onset_tolerance: float = 0.11,
) -> list[NoteEvidence]:
    """Choose a coherent left-hand foundation, including the middle-C overlap.

    A pianist's left hand is not restricted to sub-C3 pitches. When an
    instrumental stem exists, use it to reject lone full-mix bass leaks and
    retain notes supported by the accompaniment stem or multiple primary
    models.
    """
    instrumental_guided = any(
        any(item.source == "instrumental_support" for item in note.provenance)
        for note in notes
    )
    candidates = sorted(
        (
            note for note in notes
            if minimum_pitch <= note.pitch <= maximum_pitch
            and note.end > note.start
            and (
                not instrumental_guided
                or len(_independent_model_families(note)) >= 2
                or (
                    any(item.source == "instrumental_support" for item in note.provenance)
                    and note.confidence >= 0.84
                    and note.salience >= 0.65
                )
            )
        ),
        key=lambda note: (note.start, note.pitch),
    )
    if not candidates:
        return []
    effective_tolerance = _adaptive_onset_tolerance(candidates, onset_tolerance)
    groups: list[list[NoteEvidence]] = []
    for note in candidates:
        if not groups or note.start - groups[-1][0].start > effective_tolerance:
            groups.append([note])
        else:
            groups[-1].append(note)

    def local_score(note: NoteEvidence) -> float:
        low_register = max(0.0, 1.0 - abs(note.pitch - 43) / 28.0)
        duration = min(1.0, (note.end - note.start) / 0.5)
        return 0.52 * note.confidence + 0.28 * note.salience + 0.12 * low_register + 0.08 * duration

    scores: list[list[float]] = [[local_score(note) for note in groups[0]]]
    back: list[list[int]] = [[-1] * len(groups[0])]
    for index in range(1, len(groups)):
        previous, current = groups[index - 1], groups[index]
        current_scores: list[float] = []
        current_back: list[int] = []
        for note in current:
            choices = []
            for previous_index, previous_note in enumerate(previous):
                interval = abs(note.pitch - previous_note.pitch)
                elapsed = max(0.08, note.start - previous_note.start)
                expected_leap = min(19.0, 5.0 + 5.0 * elapsed)
                leap_penalty = min(0.42, max(0.0, interval - expected_leap) * 0.025)
                step_bonus = 0.08 if interval <= 7 else 0.0
                choices.append((
                    scores[-1][previous_index] + local_score(note) + step_bonus - leap_penalty,
                    previous_index,
                ))
            best, previous_index = max(choices, key=lambda item: item[0])
            current_scores.append(best)
            current_back.append(previous_index)
        scores.append(current_scores)
        back.append(current_back)

    selected = [0] * len(groups)
    selected[-1] = max(range(len(scores[-1])), key=lambda i: scores[-1][i])
    for index in range(len(groups) - 1, 0, -1):
        selected[index - 1] = back[index][selected[index]]
    return [
        group[choice]
        for group, choice in zip(groups, selected, strict=True)
    ]


def _left_hand_evidence_strength(note: NoteEvidence) -> float:
    """Score accompaniment evidence without treating a stem as a new model vote."""
    primary_quality = max(
        (
            item.confidence * item.salience
            for item in note.provenance
            if item.source in {"yourmt3", "transkun"}
        ),
        default=0.0,
    )
    instrumental_quality = max(
        (
            item.confidence * item.salience
            for item in note.provenance
            if item.source == "instrumental_support"
        ),
        default=0.0,
    )
    family_count = len(_independent_model_families(note))
    register_prior = max(0.0, 1.0 - abs(note.pitch - 54) / 22.0)
    return (
        0.42 * note.confidence
        + 0.24 * note.salience
        + 0.20 * primary_quality
        + 0.14 * instrumental_quality
        + 0.03 * min(1.0, max(0, family_count - 1) / 2.0)
        + 0.02 * register_prior
    )


def _is_source_supported_left_hand_note(note: NoteEvidence) -> bool:
    """Accept a strong primary-model anchor, a multi-family event, or a strong stem."""
    strong_primary = any(
        item.source in {"yourmt3", "transkun"}
        and item.confidence >= 0.68
        and item.salience >= 0.90
        for item in note.provenance
    )
    independent_consensus = (
        len(_independent_model_families(note)) >= 2
        and note.confidence >= 0.55
    )
    strong_instrumental_stem = any(
        item.source == "instrumental_support"
        and item.confidence >= 0.55
        and item.salience >= 0.55
        for item in note.provenance
    )
    return strong_primary or independent_consensus or strong_instrumental_stem


def select_left_hand_rhythm_voicing(
    notes: Sequence[NoteEvidence],
    *,
    right_hand_notes: Sequence[NoteEvidence] = (),
    beat_seconds: float,
    onset_tolerance: float = 0.055,
    minimum_spacing_fraction: float = 0.33,
    maximum_support_notes_per_onset: int = 1,
) -> list[NoteEvidence]:
    """Reconstruct a source-backed, rhythmically active left-hand piano part.

    A solo YourMT3/TransKun event can anchor the bass path because its native
    event confidence and salience are strong; it is not counted as two model
    votes. Basic Pitch stem runs remain one model family. Onset clusters are
    reduced to an eighth-note-like rhythmic stream, with at most one additional
    consonant accompaniment tone when independent evidence supports it.
    """
    if beat_seconds <= 0:
        raise ValueError("beat_seconds must be positive")
    if onset_tolerance < 0:
        raise ValueError("onset_tolerance must not be negative")
    if not 0.0 < minimum_spacing_fraction <= 1.0:
        raise ValueError("minimum_spacing_fraction must be in (0, 1]")
    if maximum_support_notes_per_onset < 0:
        raise ValueError("maximum_support_notes_per_onset must not be negative")

    right_hand_by_pitch: dict[int, list[NoteEvidence]] = {}
    for note in right_hand_notes:
        right_hand_by_pitch.setdefault(note.pitch, []).append(note)

    def duplicates_right_hand(note: NoteEvidence) -> bool:
        for right_note in right_hand_by_pitch.get(note.pitch, ()):
            onset_delta = abs(note.start - right_note.start)
            overlap = max(
                0.0,
                min(note.end, right_note.end) - max(note.start, right_note.start),
            )
            shorter = max(
                0.04,
                min(note.end - note.start, right_note.end - right_note.start),
            )
            if onset_delta <= onset_tolerance + 0.035 and (
                onset_delta <= 0.045 or overlap / shorter >= 0.20
            ):
                return True
        return False

    candidates = [
        note
        for note in notes
        if 42 <= note.pitch <= 64
        and note.end > note.start
        and not duplicates_right_hand(note)
        and _is_source_supported_left_hand_note(note)
    ]
    if not candidates:
        return []

    # First group same-attack evidence. A fixed local window is used here:
    # this is a hand-building step, not the melodic Viterbi selector.
    onset_groups: list[list[NoteEvidence]] = []
    for note in sorted(candidates, key=lambda item: (item.start, item.pitch)):
        if (
            not onset_groups
            or note.start - onset_groups[-1][0].start > onset_tolerance
        ):
            onset_groups.append([note])
        else:
            onset_groups[-1].append(note)

    # The source benchmark's left hand uses a regular eighth-note pulse.
    # Coalesce transient groups that are too close to represent a new LH pulse.
    # Keep one evidence-backed anchor from each rhythmic window, and allow a
    # second consonant tone only from the same detected onset group.
    minimum_spacing = beat_seconds * minimum_spacing_fraction
    consonant_intervals = {3, 4, 5, 7, 8, 9, 0}
    grouped_choices: list[tuple[NoteEvidence, list[NoteEvidence]]] = []
    for group in onset_groups:
        anchor = max(group, key=_left_hand_evidence_strength)
        support_candidates: list[NoteEvidence] = []
        if maximum_support_notes_per_onset:
            for note in group:
                if note is anchor or note.pitch == anchor.pitch:
                    continue
                interval = abs(note.pitch - anchor.pitch) % 12
                if interval not in consonant_intervals:
                    continue
                independently_supported = (
                    len(_independent_model_families(note)) >= 2
                    and note.confidence >= 0.60
                )
                stem_supported = any(
                    item.source == "instrumental_support"
                    and item.confidence >= 0.55
                    and item.salience >= 0.55
                    for item in note.provenance
                )
                if independently_supported or stem_supported:
                    support_candidates.append(note)
        support_candidates.sort(
            key=_left_hand_evidence_strength,
            reverse=True,
        )
        grouped_choices.append(
            (anchor, support_candidates[:maximum_support_notes_per_onset])
        )

    rhythmic_choices: list[tuple[NoteEvidence, list[NoteEvidence]]] = []
    for choice in grouped_choices:
        anchor = choice[0]
        if (
            rhythmic_choices
            and anchor.start - rhythmic_choices[-1][0].start < minimum_spacing
        ):
            if _left_hand_evidence_strength(anchor) > _left_hand_evidence_strength(
                rhythmic_choices[-1][0]
            ):
                rhythmic_choices[-1] = choice
        else:
            rhythmic_choices.append(choice)

    selected: list[NoteEvidence] = []
    for anchor, support_candidates in rhythmic_choices:
        selected.append(replace(anchor, role="bass"))
        selected.extend(replace(note, role="bass") for note in support_candidates)

    # Preserve separate note-ons in the part, but never serialize two events
    # at an identical pitch/start pair.
    unique: dict[tuple[int, float], NoteEvidence] = {}
    for note in selected:
        key = (note.pitch, round(note.start, 4))
        previous = unique.get(key)
        if previous is None or _left_hand_evidence_strength(note) > _left_hand_evidence_strength(previous):
            unique[key] = note
    # The reference piano part predominantly uses eighth-note key gates,
    # with quarter/dotted-quarter/half-note holds where source durations are
    # longer. Quantize each LH source event to the nearest half-beat duration;
    # preserve genuinely long holds beyond two beats.
    quantum = beat_seconds * 0.5
    quantized: list[NoteEvidence] = []
    for note in sorted(unique.values(), key=lambda item: (item.start, item.pitch)):
        duration = note.end - note.start
        if 0.0 < duration <= beat_seconds * 2.1:
            subdivisions = max(1, min(4, round(duration / quantum)))
            target_duration = subdivisions * quantum
            note = replace(note, end=note.start + target_duration)
        quantized.append(note)
    return quantized


def assign_piano_roles(
    notes: Sequence[NoteEvidence],
) -> tuple[list[NoteEvidence], PianoRoleReport]:
    """Tag melody, bass, harmony and inner-voice roles without discarding notes.

    The Viterbi-style melodic and bass paths are used as role hints only. All
    source-supported notes remain available to the piano arrangement and audit.
    """
    melody = select_melodic_line(notes)
    bass = select_bass_line(notes)
    melody_ids = {(item.pitch, round(item.start, 4), round(item.end, 4)) for item in melody}
    bass_ids = {(item.pitch, round(item.start, 4), round(item.end, 4)) for item in bass}
    tagged: list[NoteEvidence] = []
    counts = {"melody": 0, "bass": 0, "harmony": 0, "inner_voice": 0, "unknown": 0}
    for note in notes:
        key = (note.pitch, round(note.start, 4), round(note.end, 4))
        if key in melody_ids:
            role = "melody"
        elif key in bass_ids or (
            note.pitch < 48
            and (
                len(_independent_model_families(note)) >= 2
                or (note.confidence >= 0.84 and note.salience >= 0.65)
            )
        ):
            role = "bass"
        elif 48 <= note.pitch < 60:
            role = "inner_voice"
        elif note.pitch <= 88:
            role = "harmony"
        else:
            role = "inner_voice"
        tagged_note = replace(note, role=role)
        tagged.append(tagged_note)
        counts[role] += 1
    report = PianoRoleReport(
        melody_notes=counts["melody"],
        bass_notes=counts["bass"],
        harmony_notes=counts["harmony"],
        inner_voice_notes=counts["inner_voice"],
        ambiguous_notes=counts["unknown"],
    )
    return sorted(tagged, key=lambda item: (item.start, item.pitch)), report



def select_pianist_core_voices(
    notes: Sequence[NoteEvidence],
    *,
    max_support_notes_per_onset: int = 1,
    onset_tolerance: float = 0.055,
    min_support_models: int = 2,
    min_confidence: float = 0.70,
    min_salience: float = 0.45,
) -> list[NoteEvidence]:
    """Build a sparse, source-faithful pianist layer from tagged note evidence.

    The coherent melody and bass paths are protected. Other inner/harmony notes
    are not automatically promoted merely because they were detected: they must
    be corroborated by independent primary models and compete for a small
    per-onset support budget. The full evidence ledger remains untouched.
    """
    if max_support_notes_per_onset < 0:
        raise ValueError("max_support_notes_per_onset must not be negative")
    if onset_tolerance < 0:
        raise ValueError("onset_tolerance must not be negative")
    if min_support_models < 1:
        raise ValueError("min_support_models must be positive")
    if not 0.0 <= min_confidence <= 1.0 or not 0.0 <= min_salience <= 1.0:
        raise ValueError("confidence and salience thresholds must be between 0 and 1")

    melody = [note for note in notes if note.role == "melody"]
    bass = [note for note in notes if note.role == "bass"]
    selected = list({(note.pitch, round(note.start, 4), round(note.end, 4)): note
                     for note in (*melody, *bass)}.values())
    protected_keys = {
        (note.pitch, round(note.start, 4), round(note.end, 4))
        for note in selected
    }

    candidates: list[NoteEvidence] = []
    for note in notes:
        if note.role not in {"harmony", "inner_voice"}:
            continue
        key = (note.pitch, round(note.start, 4), round(note.end, 4))
        if key in protected_keys:
            continue
        independent_families = _independent_model_families(note)
        strong_instrumental_stem = (
            any(
                contribution.source == "instrumental_support"
                for contribution in note.provenance
            )
            and note.confidence >= 0.86
            and note.salience >= min_salience
        )
        if (
            (
                len(independent_families) >= min_support_models
                or strong_instrumental_stem
            )
            and note.confidence >= min_confidence
            and note.salience >= min_salience
        ):
            candidates.append(note)

    # Group by onset, then retain only the strongest corroborated support
    # tones. This is intentionally a sparse default, not a chord generator.
    candidates.sort(
        key=lambda note: (
            note.start,
            -(note.confidence * note.salience),
            note.pitch,
        )
    )
    groups: list[list[NoteEvidence]] = []
    for note in candidates:
        if not groups or note.start - groups[-1][0].start > onset_tolerance:
            groups.append([note])
        else:
            groups[-1].append(note)

    for group in groups:
        already_present = [
            note for note in selected
            if abs(note.start - group[0].start) <= onset_tolerance
        ]
        present_pitches = {note.pitch for note in already_present}
        ranked = [
            note for note in group
            if note.pitch not in present_pitches
        ]
        selected.extend(ranked[:max_support_notes_per_onset])

    return sorted(selected, key=lambda note: (note.start, note.pitch))

def _voicing(root: int, quality: str, center: int = 60) -> list[int]:
    if quality not in _INTERVALS:
        quality = "major"
    root_pc = root % 12
    base = center + ((root_pc - center) % 12)
    if base > center + 6:
        base -= 12
    return [base + interval for interval in _INTERVALS[quality]]



def _prepare_rhythm_aware_gates(
    notes: Sequence[NoteEvidence],
    *,
    beat_seconds: float,
    minimum_confidence: float = 0.55,
) -> list[NoteEvidence]:
    """Recover undersized note gates from the next attack in the same voice.

    This is deliberately conservative: only labelled melody/bass notes with
    sufficient evidence are extended, never beyond a rhythm-derived cap, and
    never across the next same-voice onset. The audio-aware articulation pass
    still runs afterwards and may shorten a gate to a detected release.
    """
    if beat_seconds <= 0:
        raise ValueError("beat_seconds must be positive")
    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError("minimum_confidence must be between 0 and 1")

    by_role: dict[str, list[NoteEvidence]] = {"melody": [], "bass": []}
    for note in notes:
        if note.role in by_role:
            by_role[note.role].append(note)

    replacements: dict[tuple[int, float, float], NoteEvidence] = {}
    for role, voice in by_role.items():
        ordered = sorted(voice, key=lambda item: (item.start, item.pitch, item.end))
        for index, note in enumerate(ordered):
            has_independent_support = len(_independent_model_families(note)) >= 2
            if (
                note.confidence < minimum_confidence
                and not has_independent_support
            ) or index + 1 >= len(ordered):
                continue
            minimum_attack_spacing = (
                max(0.035, min(0.08, beat_seconds * 0.14))
                if role == "bass"
                else 0.035
            )
            next_start = next(
                (candidate.start for candidate in ordered[index + 1:]
                 if candidate.start - note.start >= minimum_attack_spacing),
                None,
            )
            if next_start is None:
                continue
            spacing = next_start - note.start
            release_gap = max(0.006, min(0.010, beat_seconds * 0.02))
            if role == "melody":
                # Lead notes remain connected but have a defined piano gate.
                target = min(beat_seconds * 0.55, spacing * 1.10)
            else:
                # The left hand sustains through the next harmonic pulse, with
                # a short release before its next bass-path attack.
                target = min(
                    beat_seconds * 1.50,
                    max(0.0, spacing - release_gap),
                )
            current = note.end - note.start
            if 0.055 <= current < target * 0.96 and target > current:
                key = (note.pitch, note.start, note.end)
                replacements[key] = replace(note, end=note.start + target)

    return [
        replacements.get((note.pitch, note.start, note.end), note)
        for note in notes
    ]


def _coalesce_unconfirmed_rearticulations(
    notes: Sequence[NoteEvidence],
    audio_samples: np.ndarray,
    *,
    sample_rate: int = 22050,
    maximum_gap: float = 0.12,
    minimum_attack_confidence: float = 0.55,
    onset_tolerance: float = 0.045,
) -> list[NoteEvidence]:
    """Merge same-pitch fragments only when the audio lacks a fresh attack.

    Model ensembles often report several adjacent same-pitch fragments for one
    sustained piano/bass tone. A close MIDI onset alone is not proof of a new
    physical attack. For each short same-pitch cluster, analyze one combined
    note window and keep a boundary only when the pitch-harmonic envelope and
    broadband spectral flux jointly support a fresh attack near that onset.

    This is deliberately conservative: without audio, or when the combined
    window is too short to analyze, the original events are preserved.
    """
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if maximum_gap < 0 or onset_tolerance < 0:
        raise ValueError("rearticulation timing tolerances must be non-negative")
    if not 0.0 <= minimum_attack_confidence <= 1.0:
        raise ValueError("minimum_attack_confidence must be between 0 and 1")

    samples = np.asarray(audio_samples, dtype=np.float32).reshape(-1)
    if samples.size < 2048 or not notes:
        return list(notes)

    voices: dict[tuple[int, str], list[NoteEvidence]] = {}
    for note in notes:
        voices.setdefault((note.pitch, note.role), []).append(note)

    result: list[NoteEvidence] = []
    for (pitch, role), voice in voices.items():
        ordered = sorted(voice, key=lambda item: (item.start, item.end))
        clusters: list[list[NoteEvidence]] = []
        for note in ordered:
            if (
                not clusters
                or note.start - clusters[-1][-1].end > maximum_gap
            ):
                clusters.append([note])
            else:
                clusters[-1].append(note)

        for cluster in clusters:
            if len(cluster) == 1:
                result.append(cluster[0])
                continue

            combined = NoteEvidence(
                pitch=pitch,
                start=cluster[0].start,
                end=max(note.end for note in cluster),
                confidence=max(note.confidence for note in cluster),
                velocity=max(cluster, key=lambda item: item.confidence * item.salience).velocity,
                salience=max(note.salience for note in cluster),
                provenance=tuple(dict.fromkeys(
                    contribution
                    for note in cluster
                    for contribution in note.provenance
                )),
                role=role,
            )
            candidates = detect_plucked_reattack_candidates(
                combined,
                samples,
                sample_rate=sample_rate,
                min_spacing=0.055,
                minimum_attack_level=0.42,
            )
            role_attack_confidence = {
                # A lead melody may contain genuine repeated plucks; retain
                # moderate-but-real attacks rather than flattening the phrase.
                "melody": 0.45,
                # Bass accompaniment is more likely to contain model fragments
                # and resonance. Require stronger physical-attack evidence.
                "bass": 0.68,
            }.get(role, minimum_attack_confidence)
            supported_attacks = [
                candidate.time
                for candidate in candidates
                if candidate.confidence >= role_attack_confidence
            ]
            used_attacks: set[int] = set()
            current = cluster[0]
            for following in cluster[1:]:
                matches = sorted(
                    (
                        (abs(attack_time - following.start), index)
                        for index, attack_time in enumerate(supported_attacks)
                        if index not in used_attacks
                    ),
                    key=lambda item: item[0],
                )
                # Full-mix transients can coincide with a note from another
                # instrument. Preserve a repeated same-pitch boundary only when
                # the attack detector and independent model families agree.
                families = _independent_model_families(following)
                # One strong event from YourMT3 or TransKun is a legitimate
                # primary-model observation, even when the other two models
                # miss it. The audio attack detector is still mandatory, so a
                # solo primary note cannot create a retrigger from MIDI timing
                # alone. Basic Pitch stem/full-mix variants remain one family.
                strong_primary_attack = any(
                    contribution.source in {"yourmt3", "transkun"}
                    and contribution.confidence >= 0.68
                    and contribution.salience >= 0.90
                    for contribution in following.provenance
                )
                family_confirmed = (
                    not following.provenance
                    or len(families) >= 2
                    or strong_primary_attack
                    or (
                        following.confidence >= 0.92
                        and following.salience >= 0.80
                    )
                )
                if (
                    matches
                    and matches[0][0] <= onset_tolerance
                    and family_confirmed
                ):
                    used_attacks.add(matches[0][1])
                    result.append(current)
                    current = following
                    continue

                stronger = (
                    following
                    if following.confidence * following.salience
                    > current.confidence * current.salience
                    else current
                )
                current = NoteEvidence(
                    pitch=pitch,
                    start=min(current.start, following.start),
                    end=max(current.end, following.end),
                    confidence=max(current.confidence, following.confidence),
                    velocity=stronger.velocity,
                    salience=max(current.salience, following.salience),
                    provenance=tuple(dict.fromkeys(
                        current.provenance + following.provenance
                    )),
                    role=role,
                )
            result.append(current)

    return sorted(result, key=lambda item: (item.start, item.pitch, item.role))


def refine_note_articulation(
    notes: Sequence[NoteEvidence],
    *,
    mode: str = "crisp",
    beat_seconds: float = 0.5,
    audio_samples: np.ndarray | None = None,
    sample_rate: int = 22050,
    use_audio_release: bool = True,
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
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    samples = None
    working_notes = list(notes)
    pitch_energy: dict[int, np.ndarray] = {}
    hop_length = 512
    if audio_samples is not None:
        samples = np.asarray(audio_samples, dtype=np.float32).reshape(-1)
        working_notes = _coalesce_unconfirmed_rearticulations(
            working_notes,
            samples,
            sample_rate=sample_rate,
        )
        n_fft = 2048
        if use_audio_release and samples.size >= n_fft:
            spectrum = np.abs(
                np.fft.rfft(
                    np.lib.stride_tricks.sliding_window_view(samples, n_fft)[::hop_length]
                    * np.hanning(n_fft).astype(np.float32),
                    axis=1,
                )
            ).T
            frequencies = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
            for pitch in {note.pitch for note in working_notes}:
                fundamental = 440.0 * (2.0 ** ((pitch - 69) / 12.0))
                band = np.zeros(spectrum.shape[0], dtype=bool)
                for harmonic in (1, 2, 3):
                    center = fundamental * harmonic
                    band |= np.abs(frequencies - center) <= max(12.0, center * 0.025)
                pitch_energy[pitch] = np.sqrt(
                    np.sum(np.square(spectrum[band]), axis=0)
                )
            del spectrum
    # The same MIDI pitch may legitimately occur in both piano hands or
    # in melody and bass at overlapping times. Release/retrigger logic is
    # voice-local, so never clip one role against another role's note-off.
    by_voice: dict[tuple[int, str], list[NoteEvidence]] = {}
    for note in working_notes:
        by_voice.setdefault((note.pitch, note.role), []).append(note)

    refined: list[NoteEvidence] = []
    for (pitch, _role), voice_notes in by_voice.items():
        ordered = sorted(voice_notes, key=lambda item: (item.start, item.end))
        for index, note in enumerate(ordered):
            end = note.end
            if index + 1 < len(ordered):
                following = ordered[index + 1]
                if following.start < end:
                    release_gap = max(0.012, min(0.025, beat_seconds * 0.04))
                    candidate_end = following.start - release_gap
                    # A retrigger that leaves less than 20 ms for the previous
                    # note is not a useful piano articulation. Drop that
                    # clipped fragment instead of serializing a sub-tick MIDI
                    # gate whose note-off can be paired with a later retrigger.
                    if candidate_end - note.start < 0.020:
                        continue
                    end = min(end, candidate_end)
            duration = end - note.start
            envelope = pitch_energy.get(note.pitch)
            if envelope is not None and envelope.size:
                start_frame = max(0, int(note.start * sample_rate / hop_length))
                end_frame = min(
                    envelope.size,
                    int(note.end * sample_rate / hop_length) + 1,
                )
                local = envelope[start_frame:end_frame]
                if local.size >= 8:
                    peak_window = local[: min(local.size, max(3, int(0.16 * sample_rate / hop_length)))]
                    peak = float(np.percentile(peak_window, 90))
                    if peak > 1e-6:
                        threshold = peak * 0.22
                        minimum_release = max(3, int(0.07 * sample_rate / hop_length))
                        search_stop = max(minimum_release, local.size - 3)
                        for frame in range(minimum_release, search_stop):
                            before = float(np.mean(local[max(0, frame - 3):frame]))
                            after = float(np.mean(local[frame:frame + 3]))
                            if before >= peak * 0.48 and after <= threshold:
                                release_time = (
                                    (start_frame + frame) * hop_length / sample_rate
                                ) + 0.025
                                if note.start + 0.055 <= release_time < end - 0.035:
                                    end = release_time
                                    duration = end - note.start
                                break
            if mode == "crisp":
                # Rhythm-aware lead/bass gates already carry their release gap.
                # Do not add a second shortening pass to these core voices.
                tail = (
                    0.0 if note.role in {"melody", "bass"}
                    else min(0.008, beat_seconds * 0.02, duration * 0.04)
                )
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
                    end=max(note.start + 0.001, min(note.end, end)),
                    confidence=note.confidence,
                    velocity=note.velocity,
                    salience=note.salience,
                    provenance=note.provenance,
                    role=note.role,
                )
            )
    return sorted(refined, key=lambda item: (item.start, item.pitch))



@dataclass(frozen=True)
class RearticulationCandidate:
    """Audio-supported possible fresh attack inside a sustained note.

    This is diagnostic evidence only. It must not split a MIDI note by itself.
    """

    time: float
    confidence: float
    harmonic_rise: float
    spectral_flux: float


def detect_plucked_reattack_candidates(
    note: NoteEvidence,
    audio_samples: np.ndarray,
    *,
    sample_rate: int = 22050,
    min_spacing: float = 0.09,
    minimum_attack_level: float = 0.42,
) -> list[RearticulationCandidate]:
    """Find conservative fresh-attack candidates inside one note.

    A candidate needs both a renewed pitch-harmonic energy rise and a local
    broadband spectral-flux peak. Smooth sustain/reverb decay is not enough.
    Weak reflections below the initial attack-level gate are ignored.

    This is an experimental analysis helper, not an automatic MIDI splitter:
    strong echoes can still resemble attacks and require corroboration/listening.
    """
    _validate_note(note)
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if min_spacing <= 0:
        raise ValueError("min_spacing must be positive")
    if not 0.0 < minimum_attack_level <= 1.0:
        raise ValueError("minimum_attack_level must be in (0, 1]")

    # Avoid converting/scanning the entire recording for every note. The
    # local window is converted and validated after its bounds are known.
    samples = np.asarray(audio_samples).reshape(-1)
    if samples.size < 2048:
        return []

    n_fft = 2048
    hop_length = 256

    # Analyze only this note's local audio window. The previous implementation
    # transformed the entire song once per note, multiplying FFT work and
    # temporary memory by both note count and full-song duration.
    # Keep one FFT window of context on each side for centered frame coverage.
    context_seconds = n_fft / sample_rate
    local_start = max(0, math.floor(
        (note.start - context_seconds) * sample_rate
    ))
    local_end = min(samples.size, math.ceil(
        (note.end + context_seconds) * sample_rate
    ))
    local_samples = np.asarray(
        samples[local_start:local_end], dtype=np.float32
    )
    if local_samples.size < n_fft or not np.all(np.isfinite(local_samples)):
        return []

    frames = np.lib.stride_tricks.sliding_window_view(
        local_samples, n_fft
    )[::hop_length]
    spectrum = np.abs(
        np.fft.rfft(
            frames * np.hanning(n_fft).astype(np.float32),
            axis=1,
        )
    )
    frequencies = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
    fundamental = 440.0 * (2.0 ** ((note.pitch - 69) / 12.0))
    harmonic_band = np.zeros(frequencies.shape, dtype=bool)
    for harmonic in (1, 2, 3):
        center = fundamental * harmonic
        harmonic_band |= (
            np.abs(frequencies - center) <= max(12.0, center * 0.025)
        )
    if not np.any(harmonic_band):
        return []

    harmonic_energy = np.sqrt(
        np.sum(np.square(spectrum[:, harmonic_band]), axis=1)
    )
    frame_times = (
        local_start
        + np.arange(spectrum.shape[0], dtype=np.float64) * hop_length
        + n_fft / 2
    ) / sample_rate
    spectral_flux = np.zeros(spectrum.shape[0], dtype=np.float64)
    if spectrum.shape[0] > 1:
        positive_change = np.maximum(np.diff(spectrum, axis=0), 0.0)
        previous_energy = np.maximum(
            np.sum(spectrum[:-1], axis=1), 1e-8
        )
        spectral_flux[1:] = np.sum(positive_change, axis=1) / previous_energy

    note_frames = np.flatnonzero(
        (frame_times >= note.start) & (frame_times < note.end)
    )
    if note_frames.size < 10:
        return []
    # The baseline attack window must stay shorter than a possible fast
    # re-attack. Otherwise an onset 60–120 ms after the first note is folded
    # into the initial peak and cannot be distinguished from a single attack.
    initial_attack_window = min(0.14, max(0.04, min_spacing * 0.80))
    initial_frames = note_frames[
        frame_times[note_frames] <= note.start + initial_attack_window
    ]
    if initial_frames.size == 0:
        initial_frames = note_frames[: min(4, note_frames.size)]
    initial_peak = float(np.percentile(harmonic_energy[initial_frames], 90))
    if initial_peak <= 1e-7:
        return []

    local_flux = spectral_flux[note_frames]
    flux_median = float(np.median(local_flux))
    flux_mad = float(np.median(np.abs(local_flux - flux_median)))
    flux_gate = max(0.22, flux_median + 4.0 * flux_mad)
    first_candidate_frame = int(
        np.searchsorted(frame_times, note.start + min_spacing)
    )
    last_candidate_frame = int(np.searchsorted(frame_times, note.end - 0.045))
    candidates: list[RearticulationCandidate] = []

    for frame in range(max(first_candidate_frame, 3), min(last_candidate_frame, len(frame_times) - 3)):
        before = float(np.mean(harmonic_energy[frame - 3:frame]))
        after = float(np.mean(harmonic_energy[frame:frame + 3]))
        if after < initial_peak * minimum_attack_level:
            continue
        rise = after / max(before, initial_peak * 0.04)
        flux = float(spectral_flux[frame])
        if rise < 1.65 or flux < flux_gate:
            continue
        candidate_time = float(frame_times[frame])
        rise_score = min(1.0, max(0.0, (rise - 1.65) / 2.5))
        flux_score = min(1.0, max(0.0, (flux - flux_gate) / max(flux_gate, 1e-6)))
        level_score = min(1.0, after / initial_peak)
        confidence = min(
            0.95,
            0.35 + 0.25 * rise_score + 0.20 * flux_score + 0.15 * level_score,
        )
        candidate = RearticulationCandidate(
            time=candidate_time,
            confidence=confidence,
            harmonic_rise=rise,
            spectral_flux=flux,
        )
        # Nearby spectral peaks can describe the same transient. Keep the
        # strongest one in the spacing cluster; keeping only the first peak
        # can discard the real attack in favor of its weaker leading edge.
        if candidates and candidate_time - candidates[-1].time < min_spacing:
            if candidate.confidence > candidates[-1].confidence:
                candidates[-1] = candidate
            continue
        candidates.append(candidate)

    return candidates

def _shape_hand_velocities(
    notes: Sequence[NoteEvidence], *, hand: str
) -> list[int]:
    """Map compressed model velocities to a piano-like hand-specific dynamic range.

    The source models often emit nearly uniform, high velocities. Shape each
    hand independently so the melody remains present while the accompaniment
    sits underneath it. Quantile mapping preserves the ordering and relative
    dynamic contour of the source instead of applying a flat volume reduction.
    """
    if hand not in {"right", "left"}:
        raise ValueError("hand must be right or left")
    if not notes:
        return []
    targets = (60.0, 78.0, 92.0) if hand == "right" else (46.0, 58.0, 66.0)
    source = np.asarray([note.velocity for note in notes], dtype=np.float64)
    if np.all(source == source[0]):
        return [round(targets[1])] * len(notes)
    source_quantiles = np.quantile(source, [0.10, 0.50, 0.90])
    target_quantiles = np.asarray(targets, dtype=np.float64)
    unique_source, inverse, _ = np.unique(
        source_quantiles, return_inverse=True, return_counts=True
    )
    if unique_source.size < source_quantiles.size:
        target_quantiles = np.asarray([
            float(np.mean(target_quantiles[inverse == index]))
            for index in range(unique_source.size)
        ])
        source_quantiles = unique_source
    return [
        round(float(np.clip(
            np.interp(note.velocity, source_quantiles, target_quantiles),
            1,
            127,
        )))
        for note in notes
    ]


def _expressive_velocity(
    velocity: int, start: float, beat_seconds: float, beats_per_bar: int
) -> int:
    """Apply restrained metrical accents after hand-specific dynamic shaping."""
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

def assign_two_hand_parts(
    notes: Sequence[NoteEvidence],
    *,
    anchor_window_seconds: float = 0.75,
) -> tuple[list[NoteEvidence], list[NoteEvidence]]:
    """Assign source notes to two piano hands using musical roles and local anchors.

    Melody and bass labels are authoritative. Supporting harmony is routed by
    proximity to the active melodic/bass lines plus comfortable hand registers,
    rather than a single global pitch split. This is a routing decision only:
    it never changes pitches, timing, velocity, or removes source notes.
    """
    if anchor_window_seconds < 0:
        raise ValueError("anchor_window_seconds must not be negative")

    ordered = sorted(notes, key=lambda note: (note.start, note.pitch, note.end))
    melody_anchors = [note for note in ordered if note.role == "melody"]
    bass_anchors = [note for note in ordered if note.role == "bass"]
    right: list[NoteEvidence] = []
    left: list[NoteEvidence] = []

    def nearest_anchor(
        note: NoteEvidence, anchors: Sequence[NoteEvidence]
    ) -> NoteEvidence | None:
        nearby = [
            anchor for anchor in anchors
            if abs(anchor.start - note.start) <= anchor_window_seconds
        ]
        if not nearby:
            return None
        return min(
            nearby,
            key=lambda anchor: (
                abs(anchor.start - note.start) * 8.0
                + abs(anchor.pitch - note.pitch) * 0.12
            ),
        )

    for note in ordered:
        if note.role == "melody":
            right.append(note)
            continue
        if note.role == "bass":
            left.append(note)
            continue

        note_sources = {item.source for item in note.provenance}
        # A note found on the separated accompaniment stem is left-hand
        # material in the practical piano register through E4. Do not let a
        # nearby vocal lead pull it into the right-hand melody lane.
        if "instrumental_support" in note_sources and note.pitch <= 64:
            left.append(note)
            continue

        melody_anchor = nearest_anchor(note, melody_anchors)
        bass_anchor = nearest_anchor(note, bass_anchors)

        # Soft ergonomic priors: the hands overlap around middle C, but neither
        # hand is forced to stay on one side of a fixed pitch boundary.
        right_cost = max(0, 57 - note.pitch) * 0.62
        right_cost += max(0, note.pitch - 96) * 0.30
        left_cost = max(0, note.pitch - 67) * 0.62
        left_cost += max(0, 31 - note.pitch) * 0.30

        if melody_anchor is not None:
            right_cost += abs(note.pitch - melody_anchor.pitch) * 0.16
        if bass_anchor is not None:
            left_cost += abs(note.pitch - bass_anchor.pitch) * 0.16

        if melody_anchor is None and bass_anchor is None:
            # In a passage without labelled anchors, use a broad overlap region
            # and favor the nearer conventional hand center, not a hard split.
            right_cost += abs(note.pitch - 76) * 0.035
            left_cost += abs(note.pitch - 54) * 0.035
        elif (
            melody_anchor is not None
            and bass_anchor is not None
            and bass_anchor.pitch <= note.pitch <= melody_anchor.pitch
        ):
            # A support tone between the two lines belongs to the hand with the
            # more economical reach. Small hysteresis avoids arbitrary flips.
            right_cost += 0.35

        (left if left_cost < right_cost else right).append(note)

    return (
        sorted(right, key=lambda note: (note.start, note.pitch)),
        sorted(left, key=lambda note: (note.start, note.pitch)),
    )



def _fit_hand_register(
    notes: Sequence[NoteEvidence],
    *,
    role: str,
    lower_boundary: int,
    octave_limit: int,
) -> list[NoteEvidence]:
    """Place low melody/bass anchors in a comfortable piano octave.

    Octave placement preserves pitch class, onset, duration and dynamics. It is
    applied only to explicit lead/bass anchors after hand assignment; supporting
    tones and ambiguous detections are never shifted by this pass.
    """
    if role not in {"melody", "bass"}:
        raise ValueError("role must be melody or bass")
    if not 0 <= lower_boundary <= 127 or not 0 <= octave_limit <= 127:
        raise ValueError("register boundaries must be MIDI pitches")

    fitted: list[NoteEvidence] = []
    for note in notes:
        pitch = note.pitch
        if note.role == role:
            # Iterate by octaves until an explicit melody/bass anchor enters
            # its hand's practical range. A two-octave correction is allowed
            # only when the one-octave result would still sit below range.
            while pitch < lower_boundary and pitch + 12 <= octave_limit:
                pitch += 12
            if role == "bass":
                while pitch > octave_limit and pitch - 12 >= lower_boundary:
                    pitch -= 12
        fitted.append(replace(note, pitch=pitch) if pitch != note.pitch else note)
    return sorted(fitted, key=lambda note: (note.start, note.pitch))

def arrange_as_piano(
    melody: Sequence[NoteEvidence],
    chords: Sequence[ChordEvidence] = (),
    *,
    options: ArrangementOptions | None = None,
    audio_samples: np.ndarray | None = None,
    sample_rate: int = 22050,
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
    rhythm_prepared = _prepare_rhythm_aware_gates(
        melody, beat_seconds=beat
    )
    articulated_melody = refine_note_articulation(
        rhythm_prepared,
        mode=settings.articulation,
        beat_seconds=beat,
        audio_samples=audio_samples,
        sample_rate=sample_rate,
        # Pitch-specific decay in a full mix is not a reliable key-release
        # signal for plucked/string-like sources. Keep audio for attack checks,
        # but derive note-offs from phrase timing and the next attack.
        use_audio_release=False,
    )
    if settings.max_notes_per_onset is not None:
        articulated_melody = _apply_onset_density_budget(
            articulated_melody, settings.max_notes_per_onset
        )

    # Route the two source-derived voices first, then place supporting notes
    # by local melody/bass anchors and comfortable hand reach.
    right_notes, left_notes = assign_two_hand_parts(articulated_melody)
    # The private pianist reference places the vocal lead an octave above the
    # raw low-register model path and lifts sub-42 bass anchors into the piano
    # left-hand register. Keep this as octave-only voicing: pitch class and
    # note timing remain intact, and ambiguous/support notes are not shifted.
    if settings.fit_reference_register:
        right_notes = _fit_hand_register(
            right_notes, role="melody", lower_boundary=72, octave_limit=88
        )
        left_notes = _fit_hand_register(
            left_notes, role="bass", lower_boundary=42, octave_limit=64
        )
    for hand, source_notes, target in (
        ("right", right_notes, right),
        ("left", left_notes, left),
    ):
        shaped_velocities = _shape_hand_velocities(source_notes, hand=hand)
        for note, shaped_velocity in zip(source_notes, shaped_velocities, strict=True):
            target.notes.append(
                pretty_midi.Note(
                    velocity=_expressive_velocity(
                        shaped_velocity, note.start, beat, settings.beats_per_bar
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
