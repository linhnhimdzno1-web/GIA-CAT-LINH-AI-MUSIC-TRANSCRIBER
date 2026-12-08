"""MIDI construction and round-trip validation."""

from collections.abc import Iterable
from pathlib import Path

import pretty_midi


def build_midi(notes: Iterable[tuple[int, float, float, int]], *, instrument_name: str = "Transcribed Instrument",
               program: int = 0, tempo_bpm: float = 120.0) -> pretty_midi.PrettyMIDI:
    """Build MIDI from (pitch, start_seconds, end_seconds, velocity) events."""
    if not 20 <= tempo_bpm <= 300:
        raise ValueError("tempo_bpm must be between 20 and 300")
    midi = pretty_midi.PrettyMIDI(initial_tempo=tempo_bpm)
    instrument = pretty_midi.Instrument(program=program, name=instrument_name)
    for pitch, start, end, velocity in notes:
        if not 0 <= pitch <= 127:
            raise ValueError(f"MIDI pitch out of range: {pitch}")
        if start < 0 or end <= start:
            raise ValueError(f"Invalid note interval: {start}..{end}")
        if not 1 <= velocity <= 127:
            raise ValueError(f"Velocity out of range: {velocity}")
        instrument.notes.append(pretty_midi.Note(int(velocity), int(pitch), float(start), float(end)))
    instrument.notes.sort(key=lambda n: (n.start, n.pitch, n.end))
    midi.instruments.append(instrument)
    return midi


def save_midi_verified(midi: pretty_midi.PrettyMIDI, destination: str | Path) -> Path:
    """Save, reopen and validate tracks plus every note event."""
    path = Path(destination).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    midi.write(str(path))
    try:
        reopened = pretty_midi.PrettyMIDI(str(path))
        # PrettyMIDI omits empty MIDI tracks on serialization/reload. Compare
        # only tracks that actually contain events, preserving event-bearing
        # track identity while allowing a melody-only arrangement.
        expected_tracks = [track for track in midi.instruments if track.notes]
        actual_tracks = [track for track in reopened.instruments if track.notes]
        if len(actual_tracks) != len(expected_tracks):
            raise RuntimeError(
                "MIDI round-trip validation failed: event-bearing track count changed"
            )
        for index, (expected_track, actual_track) in enumerate(
            zip(expected_tracks, actual_tracks, strict=True)
        ):
            if (
                expected_track.name != actual_track.name
                or expected_track.program != actual_track.program
                or len(expected_track.notes) != len(actual_track.notes)
            ):
                raise RuntimeError(
                    f"MIDI round-trip validation failed in track {index + 1}"
                )
            expected_notes = sorted(
                expected_track.notes, key=lambda note: (note.start, note.pitch, note.end)
            )
            actual_notes = sorted(
                actual_track.notes, key=lambda note: (note.start, note.pitch, note.end)
            )
            for expected, actual in zip(expected_notes, actual_notes, strict=True):
                same_event = (
                    expected.pitch == actual.pitch
                    and expected.velocity == actual.velocity
                    and abs(expected.start - actual.start) <= 0.012
                    and abs(expected.end - actual.end) <= 0.012
                )
                if not same_event:
                    raise RuntimeError(
                        f"MIDI round-trip validation failed: note mismatch in track {index + 1}"
                    )
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return path
