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
        "same_pitch_retrigger_ratio": round(_retrigger_count(notes) / max(len(notes), 1), 3),
        "velocity_spread_p90_p10": round(
            float(np.percentile(velocities, 90) - np.percentile(velocities, 10)), 1
        ),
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
    # Heuristic structural score: it measures transcription risk, not musical
    # taste or resemblance to a reference performance. Every deduction is
    # tied to an inspectable note-level symptom reported below.
    quality_score = 100.0
    for track in tracks:
        label = str(track["name"] or f"Track {track['index']}")
        density = float(track["note_density_per_audio_second"])
        peak_polyphony = int(track["peak_polyphony"])
        short_ratio = float(track["note_duration_seconds"]["under_80ms_ratio"])
        median_velocity = float(track["velocity"]["median"])
        retrigger_ratio = float(track["same_pitch_retrigger_ratio"])
        quality_score -= min(16.0, max(0.0, short_ratio - 0.12) * 30.0)
        quality_score -= min(18.0, max(0.0, retrigger_ratio - 0.08) * 55.0)
        if int(track["note_count"]) >= 12 and float(track["velocity_spread_p90_p10"]) <= 4.0:
            quality_score -= 10.0
        if peak_polyphony > 5:
            quality_score -= min(12.0, (peak_polyphony - 5) * 2.0)
        if density > 14:
            quality_score -= min(10.0, (density - 14.0) * 0.6)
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
        elif short_ratio >= 0.20:
            warnings.append(
                f"{label}: {short_ratio:.0%} nốt ngắn hơn 80 ms; tỷ lệ cao, cần rà soát độ dài nốt."
            )
        if retrigger_ratio >= 0.18:
            warnings.append(
                f"{label}: {retrigger_ratio:.0%} số nốt có lần đánh lại cùng cao độ trong 120 ms; "
                "cần phân biệt nốt lặp thật với lỗi tách nốt."
            )
        if int(track["note_count"]) >= 12 and float(track["velocity_spread_p90_p10"]) <= 4.0:
            warnings.append(
                f"{label}: dynamics gần như phẳng (độ chênh velocity P90–P10 ≤ 4); "
                "cần kiểm tra sắc thái biểu cảm."
            )
        if median_velocity >= 115 or median_velocity <= 25:
            warnings.append(
                f"{label}: velocity trung vị {median_velocity:.0f} bất thường; cần nghe kiểm tra dynamics."
            )
        if "left hand" in label.lower() and int(track["pitch_max"]) > 60:
            warnings.append(
                f"{label}: bè tay trái có nốt vượt MIDI 60; nên kiểm tra phân chia hai tay."
            )
        if "right hand" in label.lower() and int(track["pitch_min"]) < 52:
            warnings.append(
                f"{label}: bè tay phải có nốt dưới MIDI 52; nên kiểm tra phân chia hai tay."
            )
    quality_score = int(round(max(0.0, min(100.0, quality_score))))
    diagnostics["quality_score"] = quality_score
    diagnostics["quality_label"] = (
        "Tốt" if quality_score >= 85 else
        "Có cảnh báo" if quality_score >= 70 else
        "Cần rà soát thủ công"
    )
    diagnostics["quality_score_note"] = (
        "Điểm cấu trúc heuristic dựa trên độ ngắn, nốt lặp, đa âm và dynamics; "
        "không thay thế nghe thử hoặc đối chiếu MIDI tham chiếu."
    )
    return diagnostics, warnings
