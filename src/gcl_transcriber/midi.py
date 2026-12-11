"""MIDI construction and round-trip validation."""

import os
import tempfile
from collections.abc import Iterable
from copy import deepcopy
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


def _normalize_same_pitch_overlaps(midi: pretty_midi.PrettyMIDI) -> None:
    """Normalize repeated pitches on the MIDI tick grid before serialization.

    A sub-tick note can have its note-on and note-off rounded to the same tick.
    Some readers then pair that note-off with a later retrigger, producing a
    dramatically longer note on reload. Quantize first, guarantee a one-tick
    gate where representable, and keep same-pitch retriggers non-overlapping.
    """
    for instrument in midi.instruments:
        by_pitch: dict[int, list[pretty_midi.Note]] = {}
        for note in instrument.notes:
            by_pitch.setdefault(note.pitch, []).append(note)

        normalized: list[pretty_midi.Note] = []
        for pitch, pitch_notes in by_pitch.items():
            ordered = sorted(
                pitch_notes,
                key=lambda note: (midi.time_to_tick(note.start), note.start, note.end),
            )
            tick_events: list[tuple[int, int, int]] = []
            for note in ordered:
                start_tick = max(0, int(round(midi.time_to_tick(note.start))))
                end_tick = max(start_tick + 1, int(round(midi.time_to_tick(note.end))))
                if tick_events and start_tick == tick_events[-1][0]:
                    previous_start, previous_end, previous_velocity = tick_events[-1]
                    tick_events[-1] = (
                        previous_start,
                        max(previous_end, end_tick),
                        max(previous_velocity, note.velocity),
                    )
                else:
                    tick_events.append((start_tick, end_tick, note.velocity))

            for index, (start_tick, end_tick, velocity) in enumerate(tick_events):
                if index + 1 < len(tick_events):
                    next_start_tick = tick_events[index + 1][0]
                    if end_tick > next_start_tick:
                        end_tick = next_start_tick
                if end_tick <= start_tick:
                    continue
                start = midi.tick_to_time(start_tick)
                end = midi.tick_to_time(end_tick)
                if end > start:
                    normalized.append(pretty_midi.Note(
                        velocity=velocity, pitch=pitch, start=start, end=end,
                    ))

        instrument.notes = sorted(
            normalized, key=lambda note: (note.start, note.pitch, note.end)
        )

def save_midi_verified(midi: pretty_midi.PrettyMIDI, destination: str | Path) -> Path:
    """Atomically save and verify MIDI without mutating the caller's arrangement.

    A failed round-trip must never delete or partially overwrite an existing
    destination. The temporary file is created beside the destination so the
    final os.replace stays on the same filesystem.
    """
    path = Path(destination).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    export_copy = deepcopy(midi)
    _normalize_same_pitch_overlaps(export_copy)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.stem}.", suffix=".verify.mid", dir=path.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        export_copy.write(str(temporary))
        reopened = pretty_midi.PrettyMIDI(str(temporary))
        # PrettyMIDI omits empty MIDI tracks on serialization/reload. Compare
        # only tracks that actually contain events, preserving event-bearing
        # track identity while allowing a melody-only arrangement.
        expected_tracks = [track for track in export_copy.instruments if track.notes]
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
            # MIDI time is quantized to ticks during serialization. Two
            # events whose source times differ by less than one tick can reopen
            # at the same timestamp and appear in a different sort order.
            # Match by event identity and timing tolerance, not list position.
            unmatched = list(actual_track.notes)
            expected_notes = sorted(
                expected_track.notes, key=lambda note: (note.start, note.pitch, note.end)
            )
            for expected in expected_notes:
                candidates = [
                    actual for actual in unmatched
                    if actual.pitch == expected.pitch
                    and actual.velocity == expected.velocity
                    and abs(expected.start - actual.start) <= 0.012
                    and abs(expected.end - actual.end) <= 0.012
                ]
                if candidates:
                    actual = min(
                        candidates,
                        key=lambda note: abs(expected.start - note.start)
                        + abs(expected.end - note.end),
                    )
                    unmatched.remove(actual)
                    continue
                actual = min(
                    unmatched,
                    key=lambda note: abs(expected.start - note.start)
                    + abs(expected.end - note.end),
                    default=None,
                )
                if actual is None:
                    raise RuntimeError(
                        f"MIDI round-trip validation failed: missing note in track {index + 1} "
                        f"(pitch={expected.pitch}, start={expected.start:.4f}, "
                        f"end={expected.end:.4f}, velocity={expected.velocity})"
                    )
                raise RuntimeError(
                    "MIDI round-trip validation failed: note mismatch "
                    f"in track {index + 1} (expected pitch={expected.pitch}, "
                    f"start={expected.start:.4f}, end={expected.end:.4f}, "
                    f"velocity={expected.velocity}; actual pitch={actual.pitch}, "
                    f"start={actual.start:.4f}, end={actual.end:.4f}, "
                    f"velocity={actual.velocity})"
                )
            if unmatched:
                extra = unmatched[0]
                raise RuntimeError(
                    "MIDI round-trip validation failed: unexpected extra note "
                    f"in track {index + 1} (pitch={extra.pitch}, "
                    f"start={extra.start:.4f}, end={extra.end:.4f}, "
                    f"velocity={extra.velocity})"
                )
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return path
