"""Two-track, source-aware piano reduction from separated-stem MIDI.

The primary piano export contains only a coherent right-hand melody and a
coherent left-hand bass line. Higher accompaniment and inferred chord backing
remain analysis evidence only; they are never exported as extra piano tracks.
MIDI velocity is expressive data, not model confidence.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

import pretty_midi

from .pianist import (
    ChordEvidence,
    NoteEvidence,
    select_melodic_line,
    select_piano_voices,
  )


@dataclass(frozen=True)
class ChordHypothesis:
    start: float
    end: float
    root: int
    quality: str
    score: float
    margin: float


@dataclass(frozen=True)
class ArrangementReport:
    input_tracks: int
    input_notes: int
    output_tracks: int
    output_notes: int
    melody_notes: int
    bass_notes: int
    omitted_accompaniment_notes: int
    ignored_drum_tracks: int
    duplicate_notes_removed: int
    overlap_notes_trimmed: int
    notes_shortened: int
    duration_seconds_removed: float
    tempo_bpm: float
    tempo_source: str
    analyzed_chords: int
    inferred_harmony_notes: int
    inner_voice_notes: int
    accompaniment_voice_notes: int


def _copy_note(note: pretty_midi.Note) -> pretty_midi.Note:
    return pretty_midi.Note(
        velocity=int(max(1, min(127, note.velocity))),
        pitch=int(note.pitch),
        start=max(0.0, float(note.start)),
        end=max(float(note.start) + 0.025, float(note.end)),
    )


def _deduplicate(
    notes: Iterable[pretty_midi.Note],
    *,
    onset_tolerance: float = 0.045,
    end_tolerance: float = 0.16,
) -> tuple[list[pretty_midi.Note], int]:
    """Merge near-identical same-pitch detections, not real repeated attacks."""
    ordered = sorted(notes, key=lambda n: (n.start, n.pitch, -n.velocity))
    kept: list[pretty_midi.Note] = []
    removed = 0
    for note in ordered:
        match = next(
            (
                old for old in reversed(kept[-12:])
                if old.pitch == note.pitch
                and abs(old.start - note.start) <= onset_tolerance
                and abs(old.end - note.end) <= end_tolerance
            ),
            None,
        )
        if match is None:
            kept.append(_copy_note(note))
            continue
        removed += 1
        match.start = min(match.start, note.start)
        match.end = max(match.end, note.end)
        match.velocity = max(match.velocity, note.velocity)
    return kept, removed


def _percentile(values: list[float], fraction: float) -> float:
    """Small dependency-free percentile helper for robust track-local scaling."""
    if not values:
        return 0.0
    ordered = sorted(float(value) for value in values)
    position = (len(ordered) - 1) * min(1.0, max(0.0, fraction))
    lower = int(position)
    upper = min(len(ordered) - 1, lower + 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


_CHORD_TONES = {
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


def _select_voice(
    notes: Iterable[pretty_midi.Note],
    *,
    minimum_pitch: int,
    maximum_pitch: int,
    register_center: float,
    onset_tolerance: float,
    role: str,
    chord_hypotheses: Iterable[ChordHypothesis] = (),
    minimum_duration: float = 0.055,
) -> list[pretty_midi.Note]:
    """Select one phrase-aware contour with track-local dynamics and harmony.

    Dettato MIDI does not expose calibrated note probabilities. Velocity is
    therefore used only as a mild within-track salience cue, never described as
    confidence. Reliable chord hypotheses gently support chord tones (strongly
    for bass roots); they cannot create notes or override the source stem.
    """
    if role not in {"melody", "bass"}:
        raise ValueError("role must be melody or bass")
    candidates = [
        note for note in notes
        if minimum_pitch <= note.pitch <= maximum_pitch
        and note.end - note.start >= minimum_duration
    ]
    if not candidates:
        return []

    velocity_low = _percentile([float(note.velocity) for note in candidates], 0.15)
    velocity_high = _percentile([float(note.velocity) for note in candidates], 0.85)
    velocity_span = max(1.0, velocity_high - velocity_low)
    valid_chords = [
        chord for chord in chord_hypotheses
        if chord.quality in _CHORD_TONES
        and 0 <= chord.root <= 11
        and chord.end > chord.start
        and chord.score >= 0.66
        and chord.margin >= 0.04
    ]

    evidence = []
    for note in candidates:
        relative_velocity = min(
            1.0, max(0.0, (float(note.velocity) - velocity_low) / velocity_span)
        )
        relative_duration = min(
            1.0, max(0.0, (note.end - note.start - 0.055) / 0.30)
        )
        # Dynamics and sustain are intentionally weak cues; a quiet but
        # musically important note must not disappear from the phrase.
        salience = 0.84 + 0.09 * relative_velocity + 0.07 * relative_duration

        active_chords = [
            chord for chord in valid_chords
            if chord.start <= note.start < chord.end
        ]
        if active_chords:
            chord_biases = []
            for chord in active_chords:
                strength = min(
                    1.0,
                    max(0.0, (chord.score - 0.60) / 0.30)
                    * min(1.0, chord.margin / 0.12),
                )
                interval = (note.pitch - chord.root) % 12
                if role == "bass":
                    if interval == 0:
                        bias = 0.16
                    elif interval in _CHORD_TONES[chord.quality]:
                        bias = 0.055
                    else:
                        bias = -0.075
                else:
                    bias = 0.025 if interval in _CHORD_TONES[chord.quality] else -0.018
                chord_biases.append(bias * strength)
            # Use the best supported local interpretation, not an average over
            # overlapping alternatives that may contradict one another.
            salience += max(chord_biases)

        salience = min(1.20, max(0.55, salience))
        evidence.append(
            NoteEvidence(
                pitch=int(note.pitch),
                start=float(note.start),
                end=float(note.end),
                confidence=1.0,
                velocity=int(note.velocity),
                salience=salience,
                voice=role,
            )
        )

    selected = select_melodic_line(
        evidence,
        minimum_pitch=minimum_pitch,
        maximum_pitch=maximum_pitch,
        onset_tolerance=onset_tolerance,
        register_center=register_center,
    )
    selected_keys = {
        (note.pitch, round(note.start * 1000), round(note.end * 1000))
        for note in selected
    }
    return [
        note for note in candidates
        if (note.pitch, round(note.start * 1000), round(note.end * 1000))
        in selected_keys
    ]

def _resolve_monophonic_overlaps(
    notes: Iterable[pretty_midi.Note],
    *,
    minimum_duration: float = 0.045,
    minimum_overlap: float = 0.025,
    release_gap: float = 0.008,
) -> tuple[list[pretty_midi.Note], int]:
    """Keep each hand as one clear line by trimming excessive note overlap.

    Onsets and pitches remain untouched. Only a previous note that sustains
    materially into the next attack is shortened; tiny legato overlaps remain.
    """
    ordered = sorted(
        (_copy_note(note) for note in notes),
        key=lambda note: (note.start, note.pitch),
    )
    trimmed = 0
    for previous, current in pairwise(ordered):
        overlap = previous.end - current.start
        available = current.start - previous.start
        if overlap <= minimum_overlap or available <= minimum_duration + release_gap:
            continue
        target_end = max(previous.start + minimum_duration, current.start - release_gap)
        if target_end < previous.end:
            previous.end = target_end
            trimmed += 1
    return ordered, trimmed


def _apply_crisp_articulation(
    notes: Iterable[pretty_midi.Note],
    *,
    beat_seconds: float,
    gate_ratio: float,
    release_gap: float = 0.018,
    minimum_duration: float = 0.055,
) -> tuple[list[pretty_midi.Note], int, float]:
    """Shorten overlong notes for a firm, detached piano attack.

    Source pitch and onset are immutable. Notes retain their detected duration
    when already short enough. Otherwise, note-off is capped by a hand-specific
    fraction of the beat and moved just ahead of the next attack. The melody
    receives a slightly shorter gate than the bass. This is intentionally not
    a blanket fixed-length quantizer.
    """
    if beat_seconds <= 0.0:
        raise ValueError("beat_seconds must be positive")
    if not 0.50 <= gate_ratio <= 1.05:
        raise ValueError("gate_ratio must be between 0.50 and 1.05")
    if release_gap < 0.0 or minimum_duration <= 0.0:
        raise ValueError("release_gap and minimum_duration must be non-negative")

    ordered = sorted(
        (_copy_note(note) for note in notes),
        key=lambda note: (note.start, note.pitch),
    )
    shortened = 0
    seconds_removed = 0.0
    for index, note in enumerate(ordered):
        original_end = note.end
        beat_limit = note.start + beat_seconds * gate_ratio
        next_onset_limit = float("inf")
        for next_note in ordered[index + 1:]:
            if next_note.start > note.start + 0.001:
                next_onset_limit = next_note.start - release_gap
                break
        # Never make an already short source event longer. Keep a minimum
        # playable duration only when the original detection supports it.
        target_end = min(original_end, beat_limit, next_onset_limit)
        supported_minimum = min(minimum_duration, original_end - note.start)
        target_end = max(note.start + supported_minimum, target_end)
        if target_end < original_end - 1e-6:
            note.end = target_end
            shortened += 1
            seconds_removed += original_end - target_end
    return ordered, shortened, round(seconds_removed, 4)


def _apply_polyphonic_articulation(
    notes: Iterable[pretty_midi.Note],
    *,
    beat_seconds: float,
    gate_ratio: float,
    release_gap: float = 0.018,
    minimum_duration: float = 0.055,
) -> tuple[list[pretty_midi.Note], int, float]:
    """Cap support-note tails without cutting a chord at another pitch's attack.

    The monophonic melody/bass gate intentionally releases at the next note.
    That rule is wrong for a polyphonic piano chord: an inner note must be
    allowed to sustain while another pitch enters. Here only a same-pitch
    reattack can force an early release.
    """
    if beat_seconds <= 0.0:
        raise ValueError("beat_seconds must be positive")
    if not 0.50 <= gate_ratio <= 1.10:
        raise ValueError("gate_ratio must be between 0.50 and 1.10")

    ordered = sorted(
        (_copy_note(note) for note in notes),
        key=lambda note: (note.start, note.pitch),
    )
    next_same_pitch: dict[int, list[float]] = {}
    for note in ordered:
        next_same_pitch.setdefault(note.pitch, []).append(note.start)

    shortened = 0
    seconds_removed = 0.0
    for note in ordered:
        original_end = note.end
        later_attacks = [
            onset for onset in next_same_pitch[note.pitch]
            if onset > note.start + 0.001
        ]
        next_same = min(later_attacks) if later_attacks else float("inf")
        target_end = min(
            original_end,
            note.start + beat_seconds * gate_ratio,
            next_same - release_gap,
        )
        supported_minimum = min(minimum_duration, original_end - note.start)
        target_end = max(note.start + supported_minimum, target_end)
        if target_end < original_end - 1e-6:
            note.end = target_end
            shortened += 1
            seconds_removed += original_end - target_end
    return ordered, shortened, round(seconds_removed, 4)


def arrange_source_aware_midi(
    source: pretty_midi.PrettyMIDI,
    *,
    tempo_bpm: float,
    tempo_source: str = "audio beat tracking",
    chord_hypotheses: Iterable[ChordHypothesis] = (),
) -> tuple[pretty_midi.PrettyMIDI, ArrangementReport]:
    """Create two playable piano-hand tracks with restrained source-backed polyphony.

    The vocal contour remains the right-hand lead and the dedicated bass contour
    remains the left-hand foundation. Piano/e-piano/guitar events may add one
    chord-supported accompaniment line and at most one inner tone at a melody
    attack. These are real source events, not fabricated backing notes, and
    they are merged into the same two hand tracks rather than extra tracks.
    """
    if not 40.0 <= tempo_bpm <= 240.0:
        raise ValueError("tempo_bpm must be between 40 and 240")

    chord_hypotheses = tuple(chord_hypotheses)
    melody_sources: list[pretty_midi.Note] = []
    bass_sources: list[pretty_midi.Note] = []
    low_register_fallback: list[pretty_midi.Note] = []
    support_sources: list[pretty_midi.Note] = []
    has_explicit_bass = False
    omitted_accompaniment = 0
    ignored_drums = 0
    input_notes = 0

    for instrument in source.instruments:
        input_notes += len(instrument.notes)
        if instrument.is_drum or "drum" in instrument.name.casefold():
            ignored_drums += 1
            continue
        name = instrument.name.casefold()
        if "vocal" in name or "voice" in name:
            melody_sources.extend(instrument.notes)
        elif "bass" in name:
            has_explicit_bass = has_explicit_bass or bool(instrument.notes)
            bass_sources.extend(instrument.notes)
        elif any(
            token in name
            for token in ("piano", "guitar", "synth", "keyboard", "lead")
        ):
            # The former reducer discarded every piano/keyboard event once a
            # bass stem existed. Retain mid-register evidence for restrained
            # voicing, but never copy a whole accompaniment track verbatim.
            low_register_fallback.extend(
                note for note in instrument.notes if 28 <= note.pitch < 48
            )
            if any(token in name for token in ("piano", "guitar", "keyboard")):
                support_sources.extend(
                    note for note in instrument.notes
                    if 52 <= note.pitch <= 84
                    and note.end - note.start >= 0.055
                )
            omitted_accompaniment += len(instrument.notes)

    if not has_explicit_bass:
        bass_sources.extend(low_register_fallback)
        omitted_accompaniment -= len(low_register_fallback)

    melody_source, melody_dupes = _deduplicate(melody_sources)
    bass_source, bass_dupes = _deduplicate(bass_sources)
    support_source, support_dupes = _deduplicate(support_sources)

    # Preserve the vocal source as the lead authority. Pitch and note-onset
    # remain evidence-driven; the path selector resolves overlapping harmonics.
    melody = _select_voice(
        melody_source,
        minimum_pitch=45,
        maximum_pitch=88,
        register_center=64.0,
        onset_tolerance=0.055,
        role="melody",
        chord_hypotheses=chord_hypotheses,
        minimum_duration=0.055,
    )

    # The bass stem anchors the left hand; keyboard bass is only a fallback
    # when the separator/transcriber did not return a dedicated bass track.
    bass = _select_voice(
        bass_source,
        minimum_pitch=28,
        maximum_pitch=59,
        register_center=43.0,
        onset_tolerance=0.065,
        role="bass",
        chord_hypotheses=chord_hypotheses,
        minimum_duration=0.080,
    )

    # Dettato does not currently expose calibrated note probabilities. The
    # confidence field is therefore a neutral selector weight, not a claim that
    # a note is 100% certain. Velocity and duration provide only mild salience.
    selected_inner: list[pretty_midi.Note] = []
    selected_accompaniment: list[pretty_midi.Note] = []
    valid_hypotheses = [
        chord for chord in chord_hypotheses
        if chord.quality in _CHORD_TONES
        and 0 <= chord.root <= 11
        and chord.end > chord.start
        and chord.score >= 0.66
        and chord.margin >= 0.04
    ]
    if support_source:
        velocities = [float(note.velocity) for note in support_source]
        velocity_low = _percentile(velocities, 0.15)
        velocity_high = _percentile(velocities, 0.85)
        velocity_span = max(1.0, velocity_high - velocity_low)
        evidence = []
        for note in support_source:
            relative_velocity = min(
                1.0,
                max(0.0, (float(note.velocity) - velocity_low) / velocity_span),
            )
            relative_duration = min(
                1.0, max(0.0, (note.end - note.start - 0.055) / 0.30)
            )
            evidence.append(
                NoteEvidence(
                    pitch=int(note.pitch),
                    start=float(note.start),
                    end=float(note.end),
                    confidence=1.0,
                    velocity=int(note.velocity),
                    salience=0.84 + 0.10 * relative_velocity
                    + 0.06 * relative_duration,
                    voice="accompaniment",
                )
            )

        melody_anchors = [
            NoteEvidence(
                pitch=note.pitch, start=note.start, end=note.end,
                confidence=1.0, velocity=note.velocity, salience=1.1,
                voice="melody",
            )
            for note in melody
        ]
        bass_anchors = [
            NoteEvidence(
                pitch=note.pitch, start=note.start, end=note.end,
                confidence=1.0, velocity=note.velocity, salience=1.0,
                voice="bass",
            )
            for note in bass
        ]
        chord_evidence = [
            ChordEvidence(
                start=chord.start,
                end=chord.end,
                root=chord.root,
                quality=chord.quality,
                confidence=float(chord.score),
            )
            for chord in valid_hypotheses
        ]
        voice_evidence = select_piano_voices(
            evidence,
            chord_evidence,
            onset_tolerance=0.055,
            minimum_note_duration=0.075,
            maximum_inner_voices=1,
            anchor_melody=melody_anchors,
            anchor_bass=bass_anchors,
        )

        main_notes = [*melody, *bass]
        for item in voice_evidence:
            if item.voice not in {"inner", "accompaniment"}:
                continue
            duplicate = any(
                note.pitch == item.pitch
                and abs(note.start - item.start) <= 0.045
                and min(note.end, item.end) - max(note.start, item.start) >= 0.04
                for note in main_notes
            )
            if duplicate:
                continue
            selected = pretty_midi.Note(
                velocity=int(max(1, min(127, item.velocity))),
                pitch=int(item.pitch),
                start=max(0.0, float(item.start)),
                end=max(float(item.start) + 0.025, float(item.end)),
            )
            if item.voice == "inner":
                selected_inner.append(selected)
            else:
                selected_accompaniment.append(selected)

    # Clean only the primary melody and bass contours. Applying a monophonic
    # overlap resolver to the whole hand would destroy intentional piano chords.
    melody, melody_trimmed = _resolve_monophonic_overlaps(melody)
    bass, bass_trimmed = _resolve_monophonic_overlaps(bass)

    beat_seconds = 60.0 / float(tempo_bpm)
    melody, melody_shortened, melody_seconds_removed = _apply_crisp_articulation(
        melody, beat_seconds=beat_seconds, gate_ratio=0.78
    )
    bass, bass_shortened, bass_seconds_removed = _apply_crisp_articulation(
        bass, beat_seconds=beat_seconds, gate_ratio=0.86
    )
    selected_inner, inner_shortened, inner_seconds_removed = _apply_polyphonic_articulation(
        selected_inner, beat_seconds=beat_seconds, gate_ratio=0.84
    )
    selected_accompaniment, accompaniment_shortened, accompaniment_seconds_removed = (
        _apply_polyphonic_articulation(
            selected_accompaniment, beat_seconds=beat_seconds, gate_ratio=0.88
        )
    )

    right_notes = sorted(
        [*melody, *(note for note in selected_inner if note.pitch >= 60),
         *(note for note in selected_accompaniment if note.pitch >= 60)],
        key=lambda note: (note.start, note.pitch),
    )
    left_notes = sorted(
        [*bass, *(note for note in selected_inner if note.pitch < 60),
         *(note for note in selected_accompaniment if note.pitch < 60)],
        key=lambda note: (note.start, note.pitch),
    )

    output = pretty_midi.PrettyMIDI(initial_tempo=float(tempo_bpm))
    for name, notes in (
        ("Piano - Right Hand / Melody + Voicing", right_notes),
        ("Piano - Left Hand / Bass + Support", left_notes),
    ):
        if not notes:
            continue
        track = pretty_midi.Instrument(program=0, name=name)
        track.notes = [_copy_note(note) for note in notes]
        output.instruments.append(track)

    # Every added inner/support event came from a transcribed instrument note.
    # No chord tones are synthesized from the harmony labels alone.
    support_count = len(selected_inner) + len(selected_accompaniment)
    report = ArrangementReport(
        input_tracks=len(source.instruments),
        input_notes=input_notes,
        output_tracks=len(output.instruments),
        output_notes=sum(len(track.notes) for track in output.instruments),
        melody_notes=len(melody),
        bass_notes=len(bass),
        omitted_accompaniment_notes=max(0, omitted_accompaniment - support_count),
        ignored_drum_tracks=ignored_drums,
        duplicate_notes_removed=melody_dupes + bass_dupes + support_dupes,
        overlap_notes_trimmed=melody_trimmed + bass_trimmed,
        notes_shortened=(
            melody_shortened + bass_shortened
            + inner_shortened + accompaniment_shortened
        ),
        duration_seconds_removed=round(
            melody_seconds_removed + bass_seconds_removed
            + inner_seconds_removed + accompaniment_seconds_removed,
            4,
        ),
        tempo_bpm=round(float(tempo_bpm), 3),
        tempo_source=tempo_source,
        analyzed_chords=len(valid_hypotheses),
        inferred_harmony_notes=0,
        inner_voice_notes=len(selected_inner),
        accompaniment_voice_notes=len(selected_accompaniment),
    )
    return output, report


def estimate_audio_tempo(audio_path: str) -> tuple[float, str]:
    """Estimate pulse from the full mix; avoid trusting Dettato's default 120 BPM."""
    import librosa
    import numpy as np

    samples, sample_rate = librosa.load(audio_path, sr=22050, mono=True)
    if samples.size < sample_rate * 8:
        raise ValueError("Audio is too short for a stable tempo estimate.")
    tempo, beat_times = librosa.beat.beat_track(
        y=samples, sr=sample_rate, units="time", trim=False
    )
    intervals = np.diff(np.asarray(beat_times, dtype=float))
    intervals = intervals[(intervals >= 0.30) & (intervals <= 1.20)]
    if intervals.size >= 8:
        bpm = 60.0 / float(np.median(intervals))
        source = "median detected beat interval"
    else:
        bpm_values = np.asarray(tempo, dtype=float).reshape(-1)
        bpm = float(np.median(bpm_values)) if bpm_values.size else 0.0
        source = "librosa beat tracker fallback"
    if not np.isfinite(bpm) or bpm <= 0.0:
        raise RuntimeError("Beat tracker did not return a usable tempo estimate.")
    while bpm < 60.0:
        bpm *= 2.0
    while bpm > 180.0:
        bpm /= 2.0
    if not 60.0 <= bpm <= 180.0:
        raise RuntimeError(f"Unreliable tempo estimate: {bpm:.2f} BPM")
    return round(bpm, 3), source
