"""Auditable, local quality reports for transcribed MIDI projects."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from statistics import median
from typing import Any

import numpy as np
import pretty_midi

from .pianist import NoteEvidence, ReductionReport
from .vocal_coverage import summarize_vocal_evidence_retention


def _json_default(value: object) -> object:
    """Convert NumPy scalar values from model evidence into JSON primitives."""
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _polyphony_peak(notes: list[pretty_midi.Note]) -> int:
    events = []
    for note in notes:
        events.append((note.start, 1))
        events.append((note.end, -1))
    active = peak = 0
    # Note-off before note-on at the same timestamp avoids counting a retrigger
    # as two simultaneously sounding notes.
    for _time, delta in sorted(events, key=lambda item: (item[0], item[1])):
        active += delta
        peak = max(peak, active)
    return peak


def _polyphony_area(notes: list[pretty_midi.Note]) -> float:
    """Integrate active-note count over time (note-seconds)."""
    events = []
    for note in notes:
        events.extend(((note.start, 1), (note.end, -1)))
    events.sort(key=lambda item: (item[0], item[1]))
    active = 0
    previous = 0.0
    area = 0.0
    for timestamp, delta in events:
        area += active * max(0.0, timestamp - previous)
        active += delta
        previous = timestamp
    return area


def _pedal_metrics(midi: pretty_midi.PrettyMIDI) -> dict[str, Any]:
    # Python's sort is stable: for events sharing a timestamp, preserve their
    # original track/event order instead of sorting False before True. The
    # latter can invert a same-time pedal release and leave the report falsely
    # claiming that the pedal is still held.
    events = sorted(
        (
            (event.time, event.value >= 64)
            for track in midi.instruments
            for event in track.control_changes
            if event.number == 64
        ),
        key=lambda item: item[0],
    )
    down_times: list[float] = []
    durations: list[float] = []
    down = False
    start = 0.0
    for timestamp, is_down in events:
        if is_down and not down:
            down, start = True, timestamp
            down_times.append(timestamp)
        elif not is_down and down:
            durations.append(max(0.0, timestamp - start))
            down = False
    return {
        "pedal_down_events": len(down_times),
        "completed_pedal_durations_seconds": len(durations),
        "median_pedal_duration_seconds": round(median(durations), 4) if durations else None,
        "longest_pedal_duration_seconds": round(max(durations), 4) if durations else None,
        "ends_released": not down,
    }


def summarize_midi_quality(midi: pretty_midi.PrettyMIDI) -> dict[str, Any]:
    """Return reproducible structural measurements, never a subjective beauty score."""
    notes = [note for track in midi.instruments for note in track.notes]
    duration = max((note.end for note in notes), default=0.0)
    lengths = [max(0.0, note.end - note.start) for note in notes]
    velocities = [note.velocity for note in notes]
    pitch_values = [note.pitch for note in notes]
    short_notes = sum(length <= 0.045 for length in lengths)
    long_notes = sum(length > 2.0 for length in lengths)
    velocity_mean = sum(velocities) / len(velocities) if velocities else None
    velocity_std = (
        (sum((value - velocity_mean) ** 2 for value in velocities) / len(velocities)) ** 0.5
        if velocities else None
    )
    return {
        "note_count": len(notes),
        "duration_seconds": round(duration, 4),
        "notes_per_second": round(len(notes) / duration, 4) if duration else 0.0,
        "median_note_duration_seconds": round(median(lengths), 4) if lengths else None,
        "short_note_count_at_or_below_45ms": short_notes,
        "long_note_count_over_2_seconds": long_notes,
        "long_note_ratio": round(long_notes / len(notes), 4) if notes else 0.0,
        "peak_polyphony": _polyphony_peak(notes),
        "time_weighted_average_polyphony": round(_polyphony_area(notes) / duration, 4) if duration else 0.0,
        "velocity_min": min(velocities) if velocities else None,
        "velocity_max": max(velocities) if velocities else None,
        "velocity_mean": round(velocity_mean, 3) if velocity_mean is not None else None,
        "velocity_population_std": round(velocity_std, 3) if velocity_std is not None else None,
        "pitch_min": min(pitch_values) if pitch_values else None,
        "pitch_max": max(pitch_values) if pitch_values else None,
        "track_count": len(midi.instruments),
        "pedal": _pedal_metrics(midi),
        "track_metrics": [
            {
                "track_name": track.name,
                "note_count": len(track.notes),
                "pitch_min": min((note.pitch for note in track.notes), default=None),
                "pitch_max": max((note.pitch for note in track.notes), default=None),
                "velocity_mean": round(
                    sum(note.velocity for note in track.notes) / len(track.notes), 3
                ) if track.notes else None,
                "peak_polyphony": _polyphony_peak(track.notes),
            }
            for track in midi.instruments
        ],
    }


def _serialize_evidence(notes: list[NoteEvidence]) -> list[dict[str, Any]]:
    rows = []
    for index, note in enumerate(sorted(notes, key=lambda item: (item.start, item.pitch))):
        rows.append({
            "event_id": index,
            "pitch": note.pitch,
            "start_seconds": round(note.start, 6),
            "end_seconds": round(note.end, 6),
            "duration_seconds": round(note.end - note.start, 6),
            "velocity": note.velocity,
            "confidence": round(note.confidence, 5),
            "confidence_semantics": "fusion_agreement_index_not_calibrated_probability",
            "salience": round(note.salience, 5),
            "piano_role": note.role,
            "sources": sorted({item.source for item in note.provenance}),
            "evidence": [
                {
                    "source": item.source,
                    "pitch": item.pitch,
                    "start_seconds": round(item.start, 6),
                    "end_seconds": round(item.end, 6),
                    "confidence": round(item.confidence, 5),
                    "salience": round(item.salience, 5),
                    "velocity": item.velocity,
                }
                for item in note.provenance
            ],
        })
    return rows


def write_quality_sidecar(
    midi_path: str | Path,
    source_audio_path: str | Path,
    midi: pretty_midi.PrettyMIDI,
    *,
    backend: str,
    tempo_bpm: float,
    raw_evidence: list[NoteEvidence],
    selected_evidence: list[NoteEvidence],
    reduction: ReductionReport,
    warnings: tuple[str, ...] | list[str] = (),
) -> Path:
    """Write a portable JSON sidecar explaining MIDI structure and note origins."""
    destination = Path(midi_path).with_suffix(".analysis.json")
    source = Path(source_audio_path)
    package_versions: dict[str, str | None] = {}
    for distribution in ("mt3-infer", "basic-pitch", "transkun", "demucs", "torch"):
        try:
            package_versions[distribution] = version(distribution)
        except PackageNotFoundError:
            package_versions[distribution] = None

    exported_events = []
    for track_index, instrument in enumerate(midi.instruments):
        for note in sorted(instrument.notes, key=lambda item: (item.start, item.pitch)):
            exported_events.append({
                "track_index": track_index,
                "track_name": instrument.name,
                "pitch": note.pitch,
                "start_seconds": round(note.start, 6),
                "end_seconds": round(note.end, 6),
                "duration_seconds": round(note.end - note.start, 6),
                "velocity": note.velocity,
            })

    payload = {
        "schema_version": 1,
        "application": "GIA CAT LINH AI Music Transcriber",
        "source_audio": {
            "filename": source.name,
            "size_bytes": source.stat().st_size if source.is_file() else None,
            "sha256": _sha256(source) if source.is_file() else None,
        },
        "output_midi": {
            "filename": Path(midi_path).name,
            "sha256": _sha256(Path(midi_path)) if Path(midi_path).is_file() else None,
        },
        "transcription": {
            "backend": backend,
            "tempo_bpm": round(float(tempo_bpm), 4),
            "package_versions": package_versions,
            "reduction": asdict(reduction),
        },
        "midi_quality": summarize_midi_quality(midi),
        "piano_role_counts": {
            role: sum(1 for note in selected_evidence if note.role == role)
            for role in ("melody", "bass", "harmony", "inner_voice", "unknown")
        },
        "note_evidence_ledger": {
            "fused_model_events": _serialize_evidence(raw_evidence),
            "selected_arrangement_events": _serialize_evidence(selected_evidence),
            "exported_midi_events": exported_events,
            "vocal_evidence_retention": summarize_vocal_evidence_retention(
                raw_evidence, midi
            ),
        },
        "warnings": list(warnings),
        "interpretation_notice": (
            "Structural metrics describe the MIDI file. They are not a calibrated "
            "measure of musical quality; listen and compare with a trusted reference. "
            "Per-note confidence is an agreement/timing index, not a probability."
        ),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8"
    )
    temporary.replace(destination)
    return destination
