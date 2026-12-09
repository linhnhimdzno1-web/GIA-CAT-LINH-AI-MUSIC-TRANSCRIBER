"""Two-track, source-aware piano reduction from separated-stem MIDI.

The primary piano export contains only a coherent right-hand melody and a
coherent left-hand bass line. Higher accompaniment and inferred chord backing
remain analysis evidence only; they are never exported as extra piano tracks.
MIDI velocity is expressive data, not model confidence.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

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


def _select_voice(
    notes: Iterable[pretty_midi.Note],
    *,
    minimum_pitch: int,
    maximum_pitch: int,
    register_center: float,
    onset_tolerance: float,
) -> list[pretty_midi.Note]:
    """Choose one phrase-aware contour without inventing note confidence."""
    candidates = [
        note for note in notes
        if minimum_pitch <= note.pitch <= maximum_pitch
        and note.end - note.start >= 0.045
    ]
    evidence = [
        NoteEvidence(
            pitch=int(note.pitch),
            start=float(note.start),
            end=float(note.end),
            confidence=1.0,
            velocity=int(note.velocity),
            salience=1.0,
            voice="melody",
        )
        for note in candidates
    ]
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


def arrange_source_aware_midi(
    source: pretty_midi.PrettyMIDI,
    *,
    tempo_bpm: float,
    tempo_source: str = "audio beat tracking",
    chord_hypotheses: Iterable[ChordHypothesis] = (),
) -> tuple[pretty_midi.PrettyMIDI, ArrangementReport]:
    """Export two piano parts only: vocal melody (RH) and bass line (LH).

    Piano/e-piano/guitar/synth notes above the bass register are counted for
    diagnostics but deliberately omitted from the main piano MIDI. Chord
    hypotheses are also diagnostic only and do not generate a third/fourth
    track. This keeps the melody audible and the arrangement uncluttered.
    """
    if not 40.0 <= tempo_bpm <= 240.0:
        raise ValueError("tempo_bpm must be between 40 and 240")

    melody_sources: list[pretty_midi.Note] = []
    bass_sources: list[pretty_midi.Note] = []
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
            bass_sources.extend(instrument.notes)
        elif any(
            token in name
            for token in ("piano", "guitar", "synth", "keyboard", "lead")
        ):
            # Only very low notes may reinforce the left-hand bass line.
            bass_sources.extend(
                note for note in instrument.notes if 28 <= note.pitch < 48
            )
            omitted_accompaniment += sum(
                1 for note in instrument.notes if note.pitch >= 48
            )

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
    )

    # Left hand: use the detected bass plus only low-register keyboard support.
    # A separate low contour prevents accompaniment chord clusters from
    # becoming a dense block of left-hand notes.
    bass = _select_voice(
        bass_source,
        minimum_pitch=28,
        maximum_pitch=59,
        register_center=43.0,
        onset_tolerance=0.065,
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
