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
    """Save, reopen and validate note counts; remove an invalid partial export."""
    path = Path(destination).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    expected = sum(len(track.notes) for track in midi.instruments)
    midi.write(str(path))
    reopened = pretty_midi.PrettyMIDI(str(path))
    actual = sum(len(track.notes) for track in reopened.instruments)
    if actual != expected:
        path.unlink(missing_ok=True)
        raise RuntimeError(f"MIDI round-trip validation failed: expected {expected}, got {actual}")
    return path
