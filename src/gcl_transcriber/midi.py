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
    """Make repeated same-pitch events unambiguous to standard MIDI readers.

    MIDI readers commonly pair note-off events with the oldest active note of
    the same pitch. Nested notes can therefore swap end times on reload.
    Preserve retriggers by ending the previous note at the next onset, and
    collapse exact-onset duplicates into one event.
    """
    for instrument in midi.instruments:
        by_pitch: dict[int, list[pretty_midi.Note]] = {}
        for note in instrument.notes:
            by_pitch.setdefault(note.pitch, []).append(note)
        normalized: list[pretty_midi.Note] = []
        for pitch_notes in by_pitch.values():
            ordered = sorted(pitch_notes, key=lambda n: (n.start, n.end, n.velocity))
            collapsed: list[pretty_midi.Note] = []
            for note in ordered:
                if collapsed and abs(note.start - collapsed[-1].start) <= 1e-9:
                    previous = collapsed[-1]
                    collapsed[-1] = pretty_midi.Note(
                        velocity=max(previous.velocity, note.velocity),
                        pitch=previous.pitch, start=previous.start,
                        end=max(previous.end, note.end),
                    )
                else:
                    collapsed.append(pretty_midi.Note(
                        velocity=note.velocity, pitch=note.pitch,
                        start=note.start, end=note.end,
                    ))
            for index, note in enumerate(collapsed):
                end = note.end
                if index + 1 < len(collapsed) and end > collapsed[index + 1].start:
                    end = collapsed[index + 1].start
                if end > note.start:
                    normalized.append(pretty_midi.Note(
                        velocity=note.velocity, pitch=note.pitch,
                        start=note.start, end=end,
                    ))
        instrument.notes = sorted(normalized, key=lambda n: (n.start, n.pitch, n.end))

def _validate_midi_metadata(
    expected: pretty_midi.PrettyMIDI,
    actual: pretty_midi.PrettyMIDI,
) -> None:
    """Verify global timing metadata survives MIDI serialization."""
    expected_times, expected_tempos = expected.get_tempo_changes()
    actual_times, actual_tempos = actual.get_tempo_changes()
    if len(expected_times) != len(actual_times):
        raise RuntimeError(
            "MIDI round-trip validation failed: tempo change count changed"
        )
    for index, (expected_time, actual_time, expected_tempo, actual_tempo) in enumerate(
        zip(expected_times, actual_times, expected_tempos, actual_tempos, strict=True),
        start=1,
    ):
        if abs(float(expected_time) - float(actual_time)) > 0.012 or abs(
            float(expected_tempo) - float(actual_tempo)
        ) > 0.05:
            raise RuntimeError(
                "MIDI round-trip validation failed: tempo map changed "
                f"at event {index} (expected {expected_tempo:.3f} BPM at "
                f"{expected_time:.4f}s; actual {actual_tempo:.3f} BPM at "
                f"{actual_time:.4f}s)"
            )

    # Compare meter-event positions in MIDI ticks. PrettyMIDI can report a
    # slightly different absolute-second value after rebuilding a tempo map,
    # while preserving the event's actual tick position in the file.
    expected_signatures = sorted(
        (
            item.numerator,
            item.denominator,
            int(expected.time_to_tick(item.time)),
        )
        for item in expected.time_signature_changes
    )
    actual_signatures = sorted(
        (
            item.numerator,
            item.denominator,
            int(actual.time_to_tick(item.time)),
        )
        for item in actual.time_signature_changes
    )
    if len(expected_signatures) != len(actual_signatures):
        raise RuntimeError(
            "MIDI round-trip validation failed: time-signature event count changed"
        )
    for index, (before, after) in enumerate(
        zip(expected_signatures, actual_signatures, strict=True), start=1
    ):
        if before != after:
            raise RuntimeError(
                "MIDI round-trip validation failed: time signature changed "
                f"at event {index} (expected {before}; actual {after})"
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
        _validate_midi_metadata(export_copy, reopened)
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
