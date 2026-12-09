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

from .pianist import NoteEvidence, select_melodic_line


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


def arrange_source_aware_midi(
    source: pretty_midi.PrettyMIDI,
    *,
    tempo_bpm: float,
    tempo_source: str = "audio beat tracking",
    chord_hypotheses: Iterable[ChordHypothesis] = (),
) -> tuple[pretty_midi.PrettyMIDI, ArrangementReport]:
    """Export a crisp two-part piano reduction: vocal melody (RH) and bass (LH).

    Piano/e-piano/guitar/synth accompaniment is omitted whenever a dedicated
    bass stem exists. Chord hypotheses guide selection but never add notes.
    Both hands receive tempo-aware, hand-specific note-off articulation.
    """
    if not 40.0 <= tempo_bpm <= 240.0:
        raise ValueError("tempo_bpm must be between 40 and 240")

    chord_hypotheses = tuple(chord_hypotheses)
    melody_sources: list[pretty_midi.Note] = []
    bass_sources: list[pretty_midi.Note] = []
    low_register_fallback: list[pretty_midi.Note] = []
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
            # Accompaniment may substitute for a missing bass stem, but it
            # must never compete with a separately detected bass instrument.
            low_register_fallback.extend(
                note for note in instrument.notes if 28 <= note.pitch < 48
            )
            omitted_accompaniment += len(instrument.notes)

    if not has_explicit_bass:
        bass_sources.extend(low_register_fallback)
        omitted_accompaniment -= len(low_register_fallback)

    melody_source, melody_dupes = _deduplicate(melody_sources)
    bass_source, bass_dupes = _deduplicate(bass_sources)

    # Right hand: vocal stem is the lead authority. The path selector removes
    # overlapping harmonics but preserves genuine repeated attacks and timing.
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

    # Left hand: prefer the dedicated bass stem. Low keyboard notes are only
    # a fallback when no bass source exists, never a competing second bass.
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

    melody, melody_trimmed = _resolve_monophonic_overlaps(melody)
    bass, bass_trimmed = _resolve_monophonic_overlaps(bass)

    beat_seconds = 60.0 / float(tempo_bpm)
    melody, melody_shortened, melody_seconds_removed = _apply_crisp_articulation(
        melody, beat_seconds=beat_seconds, gate_ratio=0.78
    )
    bass, bass_shortened, bass_seconds_removed = _apply_crisp_articulation(
        bass, beat_seconds=beat_seconds, gate_ratio=0.86
    )

    output = pretty_midi.PrettyMIDI(initial_tempo=float(tempo_bpm))
    for name, notes in (
        ("Piano - Right Hand / Vocal Melody", melody),
        ("Piano - Left Hand / Bass", bass),
    ):
        if not notes:
            continue
        track = pretty_midi.Instrument(program=0, name=name)
        track.notes = sorted(
            (_copy_note(note) for note in notes),
            key=lambda note: (note.start, note.pitch),
        )
        output.instruments.append(track)

    # Report chord support for analysis, but do not turn it into extra notes.
    valid_chords = sum(
        1 for chord in chord_hypotheses
        if chord.quality in {
            "major", "minor", "diminished", "augmented", "sus2", "sus4",
            "dominant7", "major7", "minor7",
        }
        and 0 <= chord.root <= 11
        and chord.end > chord.start
        and chord.score >= 0.66
        and chord.margin >= 0.04
    )

    report = ArrangementReport(
        input_tracks=len(source.instruments),
        input_notes=input_notes,
        output_tracks=len(output.instruments),
        output_notes=sum(len(track.notes) for track in output.instruments),
        melody_notes=len(melody),
        bass_notes=len(bass),
        omitted_accompaniment_notes=omitted_accompaniment,
        ignored_drum_tracks=ignored_drums,
        duplicate_notes_removed=melody_dupes + bass_dupes,
        overlap_notes_trimmed=melody_trimmed + bass_trimmed,
        notes_shortened=melody_shortened + bass_shortened,
        duration_seconds_removed=round(
            melody_seconds_removed + bass_seconds_removed, 4
        ),
        tempo_bpm=round(float(tempo_bpm), 3),
        tempo_source=tempo_source,
        analyzed_chords=valid_chords,
        inferred_harmony_notes=0,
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
