"""Structural diagnostics for exported piano MIDI files.

These metrics expose suspicious note density, register, timing and dynamics.
They are descriptive heuristics, not a substitute for listening or a reference MIDI.
"""
from __future__ import annotations

import numpy as np
import pretty_midi


def _max_polyphony(notes: list[pretty_midi.Note]) -> int:
    """Return peak simultaneous note count; note-offs precede note-ons at ties."""
    events = [
        (float(note.start), 1) for note in notes
    ] + [
        (float(note.end), -1) for note in notes
    ]
    active = peak = 0
    for _time, delta in sorted(events, key=lambda event: (event[0], event[1])):
        active += delta
        peak = max(peak, active)
    return peak


def _retrigger_count(notes: list[pretty_midi.Note], gap: float = 0.12) -> int:
    """Count same-pitch re-attacks close to the preceding note's release."""
    by_pitch: dict[int, list[pretty_midi.Note]] = {}
    for note in notes:
        by_pitch.setdefault(note.pitch, []).append(note)
    count = 0
    for pitch_notes in by_pitch.values():
        ordered = sorted(pitch_notes, key=lambda note: (note.start, note.end))
        previous_end: float | None = None
        for note in ordered:
            if previous_end is not None and -0.02 <= note.start - previous_end <= gap:
                count += 1
            previous_end = max(previous_end or 0.0, note.end)
    return count


def _same_pitch_onset_pair_count(
    notes: list[pretty_midi.Note], onset_window: float = 0.12
) -> int:
    """Count adjacent same-pitch attacks by onset spacing, independent of gate length."""
    by_pitch: dict[int, list[pretty_midi.Note]] = {}
    for note in notes:
        by_pitch.setdefault(note.pitch, []).append(note)
    return sum(
        1
        for pitch_notes in by_pitch.values()
        for previous, current in zip(
            sorted(pitch_notes, key=lambda note: (note.start, note.end)),
            sorted(pitch_notes, key=lambda note: (note.start, note.end))[1:],
        )
        if 0.0 < current.start - previous.start <= onset_window
    )


def _same_pitch_overlap_count(
    notes: list[pretty_midi.Note], tolerance: float = 0.01
) -> int:
    """Count same-pitch note pairs overlapping by more than the allowed tolerance."""
    by_pitch: dict[int, list[pretty_midi.Note]] = {}
    for note in notes:
        by_pitch.setdefault(note.pitch, []).append(note)
    overlap_count = 0
    for pitch_notes in by_pitch.values():
        ordered = sorted(pitch_notes, key=lambda note: (note.start, note.end))
        # Track every still-active earlier gate, not only the immediately
        # preceding event. A long note can contain several shorter notes;
        # comparing adjacent pairs alone would miss those nested overlaps.
        import heapq

        active_ends: list[float] = []
        for note in ordered:
            while active_ends and active_ends[0] <= note.start + tolerance:
                heapq.heappop(active_ends)
            overlap_count += len(active_ends)
            heapq.heappush(active_ends, float(note.end))
    return overlap_count


def _track_summary(
    index: int,
    track: pretty_midi.Instrument,
    audio_duration: float,
) -> dict[str, object]:
    notes = list(track.notes)
    durations = np.asarray([note.end - note.start for note in notes], dtype=float)
    velocities = np.asarray([note.velocity for note in notes], dtype=float)
    pitches = np.asarray([note.pitch for note in notes], dtype=int)
    span = max((note.end for note in notes), default=0.0) - min(
        (note.start for note in notes), default=0.0
    )
    short_ratio = float(np.mean(durations < 0.08)) if durations.size else 0.0
    return {
        "index": index,
        "name": track.name,
        "program": track.program,
        "note_count": len(notes),
        "pitch_min": int(pitches.min()),
        "pitch_max": int(pitches.max()),
        "pitch_median": round(float(np.median(pitches)), 1),
        # C4 (MIDI 60) is a useful reference point, not a hard hand boundary.
        # Occasional left-hand crossings are normal in real piano writing.
        "notes_above_middle_c": int(np.count_nonzero(pitches > 60)),
        "notes_above_middle_c_ratio": round(
            float(np.mean(pitches > 60)), 3
        ),
        "duration_seconds": round(float(span), 3),
        "note_density_per_audio_second": round(
            len(notes) / max(audio_duration, 1e-6), 3
        ),
        "note_duration_seconds": {
            "median": round(float(np.median(durations)), 3),
            "p90": round(float(np.percentile(durations, 90)), 3),
            "under_80ms_ratio": round(short_ratio, 3),
        },
        "velocity": {
            "p10": round(float(np.percentile(velocities, 10)), 1),
            "median": round(float(np.median(velocities)), 1),
            "p90": round(float(np.percentile(velocities, 90)), 1),
        },
        "peak_polyphony": _max_polyphony(notes),
        "same_pitch_retriggers_within_120ms": _retrigger_count(notes),
        "same_pitch_onset_pairs_within_120ms": _same_pitch_onset_pair_count(notes),
        "same_pitch_overlapping_pairs_over_10ms": _same_pitch_overlap_count(notes),
    }


def summarize_midi_structure(
    midi: pretty_midi.PrettyMIDI,
    audio_duration: float,
) -> tuple[dict[str, object], list[str]]:
    """Summarize note behavior and emit conservative, explainable warnings."""
    if audio_duration <= 0:
        raise ValueError("audio_duration must be positive")
    all_notes = [note for track in midi.instruments for note in track.notes]
    if not all_notes:
        raise ValueError("MIDI contains no note events")

    tracks = [
        _track_summary(index, track, audio_duration)
        for index, track in enumerate(midi.instruments, start=1)
        if track.notes
    ]
    diagnostics: dict[str, object] = {
        "midi_tracks": len(midi.instruments),
        "track_summaries": tracks,
        "pitch_min": min(note.pitch for note in all_notes),
        "pitch_max": max(note.pitch for note in all_notes),
        "note_duration_seconds": {
            "median": round(float(np.median(
                [note.end - note.start for note in all_notes]
            )), 3),
        },
    }

    warnings: list[str] = []
    for track in tracks:
        label = str(track["name"] or f"Track {track['index']}")
        density = float(track["note_density_per_audio_second"])
        peak_polyphony = int(track["peak_polyphony"])
        short_ratio = float(track["note_duration_seconds"]["under_80ms_ratio"])
        median_velocity = float(track["velocity"]["median"])
        same_pitch_overlaps = int(track["same_pitch_overlapping_pairs_over_10ms"])
        if same_pitch_overlaps:
            warnings.append(
                f"{label}: có {same_pitch_overlaps} cặp nốt cùng cao độ chồng nhau "
                "trên 10 ms; nên kiểm tra lỗi tái đánh/gộp nốt."
            )
        if density > 18:
            warnings.append(
                f"{label}: mật độ {density:.1f} nốt/giây cao; cần nghe kiểm tra nốt thừa."
            )
        if peak_polyphony > 8:
            warnings.append(
                f"{label}: có lúc chồng {peak_polyphony} nốt; có thể quá dày cho piano."
            )
        if short_ratio > 0.60:
            warnings.append(
                f"{label}: {short_ratio:.0%} nốt ngắn hơn 80 ms; cần kiểm tra lỗi bắt transient."
            )
        if median_velocity >= 115 or median_velocity <= 25:
            warnings.append(
                f"{label}: velocity trung vị {median_velocity:.0f} bất thường; cần nghe kiểm tra dynamics."
            )
        if "left hand" in label.lower():
            crossover_ratio = float(track["notes_above_middle_c_ratio"])
            highest_pitch = int(track["pitch_max"])
            # A few notes above middle C are routine hand crossings. Flag a
            # persistent crossover (>25% of the hand) or a distinctly high
            # left-hand excursion (above G5), not a single C4/E4 chord tone.
            if crossover_ratio > 0.25 or highest_pitch > 79:
                warnings.append(
                    f"{label} (tay trái): {int(track['notes_above_middle_c'])}/"
                    f"{int(track['note_count'])} nốt vượt MIDI 60 "
                    f"({crossover_ratio:.0%}); nên kiểm tra phân chia hai tay."
                )
        if "right hand" in label.lower() and int(track["pitch_min"]) < 52:
            warnings.append(
                f"{label}: bè tay phải có nốt dưới MIDI 52; nên kiểm tra phân chia hai tay."
            )
    return diagnostics, warnings
