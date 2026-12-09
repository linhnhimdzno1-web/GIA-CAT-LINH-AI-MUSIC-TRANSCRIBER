"""Source-aware, evidence-preserving conversion of Dettato stem MIDI into piano parts.

This stage is deliberately conservative: it does not invent chord tones or treat
velocity as model confidence. It uses stem identity and instrument role, removes
duplicate drum detections, and keeps the detected musical events in piano tracks.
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
    accompaniment_notes: int
    ignored_drum_tracks: int
    duplicate_notes_removed: int
    tempo_bpm: float
    tempo_source: str
    inferred_chords: int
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
    """Merge only near-identical same-pitch detections, not repeated attacks."""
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


def _limit_onset_chords(
    notes: Iterable[pretty_midi.Note],
    *,
    max_simultaneous: int = 5,
    onset_window: float = 0.055,
) -> list[pretty_midi.Note]:
    """Limit transcription bursts while preserving sequential/arpeggiated notes."""
    ordered = sorted(notes, key=lambda n: (n.start, -n.velocity, n.pitch))
    result: list[pretty_midi.Note] = []
    cluster: list[pretty_midi.Note] = []
    cluster_start: float | None = None

    def flush() -> None:
        if not cluster:
            return
        # Prefer distinct pitches and stronger attacks; repeated notes remain
        # separate when their onsets fall outside the short chord window.
        selected: list[pretty_midi.Note] = []
        seen: set[int] = set()
        for item in sorted(cluster, key=lambda n: (-n.velocity, n.pitch, n.start)):
            if item.pitch in seen:
                continue
            selected.append(item)
            seen.add(item.pitch)
            if len(selected) >= max_simultaneous:
                break
        result.extend(selected)

    for note in ordered:
        if cluster_start is None or note.start - cluster_start <= onset_window:
            cluster.append(note)
            if cluster_start is None:
                cluster_start = note.start
        else:
            flush()
            cluster = [note]
            cluster_start = note.start
    flush()
    return sorted(result, key=lambda n: (n.start, n.pitch))


def _limit_active_polyphony(
    notes: Iterable[pretty_midi.Note], *, max_active: int = 5
) -> list[pretty_midi.Note]:
    """Prevent overlapping source events from exceeding playable accompaniment density.

    Stronger attacks are preferred when notes begin together. A note is never
    shortened or moved; only lower-priority overlapping events are omitted.
    Sequential notes remain available once preceding notes have ended.
    """
    if max_active < 1:
        raise ValueError("max_active must be positive")
    kept: list[pretty_midi.Note] = []
    active: list[pretty_midi.Note] = []
    for note in sorted(notes, key=lambda n: (n.start, -n.velocity, n.pitch)):
        active = [old for old in active if old.end > note.start + 1e-9]
        if len(active) >= max_active:
            continue
        kept.append(note)
        active.append(note)
    return sorted(kept, key=lambda n: (n.start, n.pitch))


def arrange_source_aware_midi(
    source: pretty_midi.PrettyMIDI,
    *,
    tempo_bpm: float,
    tempo_source: str = "audio beat tracking",
    max_accompaniment_polyphony: int = 5,
    chord_hypotheses: Iterable[ChordHypothesis] = (),
) -> tuple[pretty_midi.PrettyMIDI, ArrangementReport]:
    """Create RH melody, LH bass and piano accompaniment from labelled stems."""
    if not 40.0 <= tempo_bpm <= 240.0:
        raise ValueError("tempo_bpm must be between 40 and 240")
    if max_accompaniment_polyphony < 1:
        raise ValueError("max_accompaniment_polyphony must be positive")

    melody_sources: list[pretty_midi.Note] = []
    bass_sources: list[pretty_midi.Note] = []
    accompaniment_sources: list[pretty_midi.Note] = []
    ignored_drums = 0
    input_notes = 0

    for instrument in source.instruments:
        input_notes += len(instrument.notes)
        if instrument.is_drum or "drum" in instrument.name.lower():
            ignored_drums += 1
            continue
        name = instrument.name.lower()
        if "vocal" in name or "voice" in name:
            melody_sources.extend(instrument.notes)
        elif "bass" in name:
            bass_sources.extend(instrument.notes)
        elif any(token in name for token in ("piano", "guitar", "synth", "keyboard", "lead")):
            # Low-register keys/guitar notes belong with the left-hand bass part.
            bass_sources.extend(note for note in instrument.notes if note.pitch < 48)
            accompaniment_sources.extend(note for note in instrument.notes if note.pitch >= 48)

    melody, melody_dupes = _deduplicate(melody_sources)
    # Dettato may emit simultaneous vocal harmonics/backing events. Keep a
    # coherent lead contour for the pianist's right hand, using neutral
    # evidence weights rather than claiming calibrated model confidence.
    melody_evidence = [
        NoteEvidence(
            pitch=note.pitch,
            start=note.start,
            end=note.end,
            confidence=1.0,
            velocity=note.velocity,
            salience=1.0,
            voice="melody",
        )
        for note in melody
        if 45 <= note.pitch <= 88
    ]
    melody_path = select_melodic_line(
        melody_evidence,
        minimum_pitch=45,
        maximum_pitch=88,
        onset_tolerance=0.055,
        register_center=64.0,
    )
    melody_keys = {(note.pitch, round(note.start * 1000)) for note in melody_path}
    melody = [
        note for note in melody
        if (note.pitch, round(note.start * 1000)) in melody_keys
    ]
    bass, bass_dupes = _deduplicate(bass_sources)
    accompaniment, accompaniment_dupes = _deduplicate(accompaniment_sources)

    # The vocal stem is the primary melody authority. Keep its original register
    # and expressive timing; never octave-shift by a generic pitch threshold.
    accompaniment = [
        note for note in accompaniment
        if not any(
            note.pitch == lead.pitch and abs(note.start - lead.start) <= 0.055
            for lead in melody
        )
    ]
    accompaniment = _limit_onset_chords(
        accompaniment, max_simultaneous=max_accompaniment_polyphony
    )
    accompaniment = _limit_active_polyphony(
        accompaniment, max_active=max_accompaniment_polyphony
    )

    output = pretty_midi.PrettyMIDI(initial_tempo=float(tempo_bpm))
    parts = (
        ("Piano - Right Hand / Vocal Melody", melody),
        ("Piano - Left Hand / Bass", bass),
        ("Piano - Accompaniment", accompaniment),
    )
    for name, notes in parts:
        if not notes:
            continue
        track = pretty_midi.Instrument(program=0, name=name)
        track.notes = sorted((_copy_note(n) for n in notes), key=lambda n: (n.start, n.pitch))
        output.instruments.append(track)

    harmony_track = pretty_midi.Instrument(
        program=0, name="Piano - Audio-Supported Harmony"
    )
    chord_intervals = {
        "major": (0, 4, 7), "minor": (0, 3, 7),
        "diminished": (0, 3, 6), "augmented": (0, 4, 8),
        "sus2": (0, 2, 7), "sus4": (0, 5, 7),
        "dominant7": (0, 4, 7, 10), "major7": (0, 4, 7, 11),
        "minor7": (0, 3, 7, 10),
    }
    accepted_chords = 0
    beat_seconds = 60.0 / tempo_bpm
    occupied = [
        note for track in output.instruments for note in track.notes
    ]
    for chord in sorted(chord_hypotheses, key=lambda item: item.start):
        if (
            chord.quality not in chord_intervals
            or not 0 <= chord.root <= 11
            or chord.end <= chord.start
            or chord.score < 0.66
            or chord.margin < 0.04
        ):
            continue
        root_pitch = 48 + chord.root
        if root_pitch > 54:
            root_pitch -= 12
        tones = [root_pitch + interval for interval in chord_intervals[chord.quality]]
        bass_pitch = max(36, root_pitch - 12)
        pattern = [bass_pitch, *tones]
        step = beat_seconds * (0.5 if chord.end - chord.start >= 1.4 else 1.0)
        cursor = chord.start
        index = 0
        while cursor < chord.end - 0.04:
            pitch = pattern[index % len(pattern)]
            duration = min(beat_seconds * 0.78, chord.end - cursor)
            duplicate = any(
                old.pitch == pitch and abs(old.start - cursor) <= 0.07
                for old in occupied
            ) or any(
                old.pitch == pitch and abs(old.start - cursor) <= 0.07
                for old in harmony_track.notes
            )
            if not duplicate and duration >= 0.06:
                harmony_track.notes.append(
                    pretty_midi.Note(
                        velocity=58 if index % len(pattern) == 0 else 48,
                        pitch=pitch,
                        start=cursor,
                        end=cursor + duration,
                    )
                )
            cursor += step
            index += 1
        accepted_chords += 1

    if harmony_track.notes:
        harmony_track.notes.sort(key=lambda n: (n.start, n.pitch))
        output.instruments.append(harmony_track)

    report = ArrangementReport(
        input_tracks=len(source.instruments),
        input_notes=input_notes,
        output_tracks=len(output.instruments),
        output_notes=sum(len(track.notes) for track in output.instruments),
        melody_notes=len(melody),
        bass_notes=len(bass),
        accompaniment_notes=len(accompaniment),
        ignored_drum_tracks=ignored_drums,
        duplicate_notes_removed=melody_dupes + bass_dupes + accompaniment_dupes,
        tempo_bpm=round(float(tempo_bpm), 3),
        tempo_source=tempo_source,
        inferred_chords=accepted_chords,
        inferred_harmony_notes=len(harmony_track.notes),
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
