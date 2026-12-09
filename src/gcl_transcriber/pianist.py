"""Pianist-minded musical reduction and piano arrangement.

This deterministic layer does not pretend to transcribe audio. It turns
probabilistic note/chord evidence from transcription backends into a playable,
musically prioritized piano sketch.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

import pretty_midi


@dataclass(frozen=True)
class NoteEvidence:
    pitch: int
    start: float
    end: float
    confidence: float = 1.0
    velocity: int = 80
    salience: float = 1.0
    voice: str = "source"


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


@dataclass(frozen=True)
class ReductionReport:
    input_notes: int
    kept_notes: int
    removed_low_value: int
    removed_duplicates: int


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
    if note.voice not in {"source", "melody", "bass", "accompaniment", "inner"}:
        raise ValueError(f"Unsupported piano voice role: {note.voice}")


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
            )

    kept.sort(key=lambda n: (n.start, n.pitch))
    return kept, ReductionReport(
        input_notes=len(source),
        kept_notes=len(kept),
        removed_low_value=len(source) - len(candidates),
        removed_duplicates=duplicates,
    )



def select_melodic_line(
    notes: Sequence[NoteEvidence],
    *,
    minimum_pitch: int = 55,
    maximum_pitch: int = 88,
    onset_tolerance: float = 0.085,
    register_center: float = 72.0,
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
    if not minimum_pitch <= register_center <= maximum_pitch:
        raise ValueError("register_center must lie inside the selected pitch range")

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
        # Onset tolerance is for rolled/simultaneous chord attacks, not a
        # license to collapse fast successive melody notes. Two candidates
        # share a chord group only when their sounding intervals overlap
        # materially; repeated attacks on the same pitch stay independent.
        overlapping_group = None
        if groups and note.start - groups[-1][0].start <= onset_tolerance:
            for member in groups[-1]:
                overlap = min(member.end, note.end) - max(member.start, note.start)
                if (
                    member.pitch != note.pitch
                    and overlap >= 0.045
                ):
                    overlapping_group = groups[-1]
                    break
        if overlapping_group is None:
            groups.append([note])
        else:
            overlapping_group.append(note)

    def evidence_score(note: NoteEvidence) -> float:
        register = max(0.0, 1.0 - abs(note.pitch - register_center) / 36.0)
        duration = min(1.0, (note.end - note.start) / 0.45)
        return (
            0.42 * note.confidence
            + 0.28 * note.salience
            + 0.22 * register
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

    def solve_phrase(phrase_groups: list[list[NoteEvidence]]) -> list[NoteEvidence]:
        # Solve each audible phrase independently. A long silence or section
        # break must not let an earlier register choice bias a later phrase.
        path_scores: list[list[float]] = [
            [evidence_score(note) for note in phrase_groups[0]]
        ]
        backpointers: list[list[int]] = [[-1] * len(phrase_groups[0])]
        for group_index in range(1, len(phrase_groups)):
            previous_group = phrase_groups[group_index - 1]
            current_group = phrase_groups[group_index]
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

        selected_indices = [0] * len(phrase_groups)
        selected_indices[-1] = max(
            range(len(path_scores[-1])),
            key=lambda index: path_scores[-1][index],
        )
        for group_index in range(len(phrase_groups) - 1, 0, -1):
            selected_indices[group_index - 1] = backpointers[group_index][
                selected_indices[group_index]
            ]
        return [
            group[selected_index]
            for group, selected_index in zip(
                phrase_groups, selected_indices, strict=True
            )
        ]

    selected: list[NoteEvidence] = []
    phrase: list[list[NoteEvidence]] = []
    maximum_phrase_gap = max(0.9, onset_tolerance * 8.0)
    for group in groups:
        if phrase and group[0].start - phrase[-1][0].start > maximum_phrase_gap:
            selected.extend(solve_phrase(phrase))
            phrase = []
        phrase.append(group)
    if phrase:
        selected.extend(solve_phrase(phrase))
    return selected


def select_piano_voices(
    notes: Sequence[NoteEvidence],
    chords: Sequence[ChordEvidence] = (),
    *,
    onset_tolerance: float = 0.045,
    minimum_note_duration: float = 0.075,
    maximum_inner_voices: int = 2,
    anchor_melody: Sequence[NoteEvidence] | None = None,
    anchor_bass: Sequence[NoteEvidence] | None = None,
) -> list[NoteEvidence]:
    """Reduce mixed polyphonic evidence into role-labelled piano source voices.

    Melody and bass use separate continuity paths. A third, chord-supported
    path can recover arpeggiated accompaniment that begins under a sustained
    melody note; simultaneous inner tones are admitted only with local chord
    support. The returned voice role is preserved as a separate MIDI track.
    """
    if onset_tolerance < 0 or minimum_note_duration < 0:
        raise ValueError("Timing limits must not be negative")
    if maximum_inner_voices < 0:
        raise ValueError("maximum_inner_voices must not be negative")
    if not notes:
        return []

    eligible = [
        note for note in notes
        if note.end - note.start >= minimum_note_duration
        or (note.confidence >= 0.92 and note.salience >= 0.92)
    ]
    if not eligible:
        return []

    for anchors in (anchor_melody, anchor_bass):
        if anchors is not None:
            for anchor in anchors:
                _validate_note(anchor)

    if anchor_melody is None:
        # A lower note that begins underneath a still-sounding, stronger upper
        # note is often accompaniment rather than a new melody syllable.
        def is_lower_overlap_support(note: NoteEvidence) -> bool:
            if note.confidence >= 0.95 and note.salience >= 0.95:
                return False
            return any(
                anchor.pitch - note.pitch >= 8
                and anchor.start < note.start - 0.01
                and anchor.start <= note.start < anchor.end - 0.04
                and anchor.confidence * anchor.salience
                >= note.confidence * note.salience * 0.78
                for anchor in eligible
            )

        melody_candidates = [
            note for note in eligible if not is_lower_overlap_support(note)
        ]
        melody = select_melodic_line(
            melody_candidates,
            minimum_pitch=60,
            maximum_pitch=88,
            onset_tolerance=onset_tolerance,
            register_center=74.0,
        )
    else:
        # The caller may supply a vocal-derived melody so unrelated instrument
        # attacks cannot replace the lead merely because they are louder.
        melody = list(anchor_melody)

    if anchor_bass is None:
        bass = select_melodic_line(
            eligible,
            minimum_pitch=36,
            maximum_pitch=59,
            onset_tolerance=onset_tolerance,
            register_center=46.0,
        )
    else:
        bass = list(anchor_bass)

    melody = [replace(note, voice="melody") for note in melody]
    bass = [replace(note, voice="bass") for note in bass]

    chord_intervals = {
        "major": (0, 4, 7), "minor": (0, 3, 7),
        "diminished": (0, 3, 6), "augmented": (0, 4, 8),
        "sus2": (0, 2, 7), "sus4": (0, 5, 7),
        "dominant7": (0, 4, 7, 10), "major7": (0, 4, 7, 11),
        "minor7": (0, 3, 7, 10),
    }
    # Recover one sustained, chord-supported accompaniment contour as well as
    # simultaneous inner chord tones. This matters for arpeggiated backing:
    # those notes are not simultaneous with the melody, so an onset-only chord
    # picker would otherwise throw the entire accompaniment away.
    claimed: set[tuple[int, int]] = {
        (note.pitch, round(note.start * 1000)) for note in (*melody, *bass)
    }

    def supported_chord_tone(note: NoteEvidence) -> bool:
        for chord in chords:
            if not (
                chord.start <= note.start < chord.end
                and chord.confidence >= 0.62
                and chord.quality in chord_intervals
            ):
                continue
            if (note.pitch - chord.root) % 12 in chord_intervals[chord.quality]:
                return True
        return False

    accompaniment_candidates = [
        note for note in eligible
        if 52 <= note.pitch <= 84
        and (note.pitch, round(note.start * 1000)) not in claimed
        # Preserve notes near a lead attack for the inner-voice selector.
        # The accompaniment contour is for independent arpeggio movement.
        and not any(
            abs(note.start - lead.start) <= onset_tolerance
            for lead in melody
        )
        and supported_chord_tone(note)
    ]
    accompaniment_line = select_melodic_line(
        accompaniment_candidates,
        minimum_pitch=52,
        maximum_pitch=84,
        onset_tolerance=onset_tolerance,
        register_center=67.0,
    )
    if (
        len(accompaniment_line) < 3
        or sum(note.confidence * note.salience for note in accompaniment_line)
        / max(1, len(accompaniment_line)) < 0.55
    ):
        accompaniment_line = []
    accompaniment_line = [
        replace(note, voice="accompaniment") for note in accompaniment_line
    ]
    claimed.update(
        (note.pitch, round(note.start * 1000)) for note in accompaniment_line
    )

    inner: list[NoteEvidence] = []
    for lead in melody:
        if maximum_inner_voices == 0:
            continue
        active_chords = [
            chord for chord in chords
            if chord.start <= lead.start < chord.end
            and chord.confidence >= 0.62
            and chord.quality in chord_intervals
        ]
        if active_chords:
            chord = max(active_chords, key=lambda item: item.confidence)
            pcs = {
                (chord.root + interval) % 12
                for interval in chord_intervals[chord.quality]
            }
            candidates = [
                note for note in eligible
                if 60 <= note.pitch <= 84
                and note.pitch != lead.pitch
                and note.pitch % 12 in pcs
                and abs(note.start - lead.start) <= onset_tolerance
                and note.end > lead.start
                and (note.pitch, round(note.start * 1000)) not in claimed
            ]
        else:
            # If the chord analyzer is uncertain, preserve only exceptionally
            # strong simultaneous notes that independently form a recognizable
            # triad/seventh pitch-class set with the lead. This protects clear
            # piano chords without promoting ordinary weak competing events.
            candidates = [
                note for note in eligible
                if 60 <= note.pitch <= 84
                and note.pitch != lead.pitch
                and note.confidence >= 0.86
                and note.salience >= 0.84
                and lead.confidence >= 0.86
                and lead.salience >= 0.84
                and abs(note.start - lead.start) <= onset_tolerance
                and note.end > lead.start
                # Without reliable chord evidence, simultaneous attacks alone
                # are not enough: competing short notes often overlap a melody.
                # Require comparable sustain to the lead before treating the
                # cluster as a performed piano chord.
                and (note.end - note.start)
                >= 0.85 * (lead.end - lead.start)
                and (note.pitch, round(note.start * 1000)) not in claimed
            ]
            cluster_pitch_classes = {
                lead.pitch % 12, *(note.pitch % 12 for note in candidates)
            }
            has_chord_shape = any(
                len(cluster_pitch_classes.intersection(
                    {(root + interval) % 12 for interval in intervals}
                )) >= 3
                for intervals in chord_intervals.values()
                for root in range(12)
            )
            if not has_chord_shape:
                candidates = []
        candidates.sort(
            key=lambda note: (
                -(note.confidence * note.salience),
                abs(note.start - lead.start),
                -note.end,
            )
        )
        accepted = 0
        for note in candidates:
            identity = (note.pitch, round(note.start * 1000))
            if identity in claimed:
                continue
            inner.append(replace(note, voice="inner"))
            claimed.add(identity)
            accepted += 1
            if accepted >= maximum_inner_voices:
                break

    # Keep a deterministic, non-duplicated event set. Never alter source timing.
    unique: dict[tuple[int, int, int], NoteEvidence] = {}
    for note in (*melody, *bass, *accompaniment_line, *inner):
        key = (note.pitch, round(note.start * 1000), round(note.end * 1000))
        old = unique.get(key)
        if old is None or note.confidence * note.salience > old.confidence * old.salience:
            unique[key] = note
    return sorted(unique.values(), key=lambda note: (note.start, note.pitch))



def _voicing(root: int, quality: str, center: int = 60) -> list[int]:
    if quality not in _INTERVALS:
        quality = "major"
    root_pc = root % 12
    base = center + ((root_pc - center) % 12)
    if base > center + 6:
        base -= 12
    return [base + interval for interval in _INTERVALS[quality]]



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
    """Create a role-aware piano arrangement from source notes and chord evidence.

    Source melody, bass and accompaniment retain separate MIDI tracks. Optional
    chord evidence can create an additional inferred-harmony track; without it,
    the function never invents supporting notes.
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
    # Keep detected accompaniment independently editable/mutable; never
    # merge it with the optional generated-harmony track.
    source_accompaniment = pretty_midi.Instrument(
        program=settings.accompaniment_program, name="Piano - Source Accompaniment"
    )
    inferred = pretty_midi.Instrument(
        program=settings.accompaniment_program, name="Piano - Inferred Harmony"
    )

    beat = 60.0 / settings.tempo_bpm

    # Keep low-register source notes in the left hand; the right hand carries
    # the upper melodic line. This is a register-based first arrangement pass.
    for note in sorted(melody, key=lambda n: (n.start, n.pitch)):
        if note.voice in {"inner", "accompaniment"}:
            target = source_accompaniment
        elif note.voice == "bass" or note.pitch < 55:
            target = left
        else:
            target = right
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
    if source_accompaniment.notes:
        source_accompaniment.notes.sort(key=lambda n: (n.start, n.pitch))
        midi.instruments.append(source_accompaniment)
    if inferred.notes:
        midi.instruments.append(inferred)
    return midi
