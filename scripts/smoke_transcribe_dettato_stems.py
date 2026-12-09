"""Transcribe vocals and instrumental stems independently with Dettato.

This is an A/B evaluation stage. It preserves stem provenance and does not
pretend the two source classes have the same confidence or musical role.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pretty_midi

def _track_metrics(track: pretty_midi.Instrument) -> dict[str, object]:
    notes = list(track.notes)
    if not notes:
        return {
            "name": track.name,
            "program": track.program,
            "is_drum": track.is_drum,
            "note_count": 0,
        }
    durations = np.asarray([note.end - note.start for note in notes], dtype=float)
    velocities = np.asarray([note.velocity for note in notes], dtype=float)
    return {
        "name": track.name,
        "program": track.program,
        "is_drum": track.is_drum,
        "note_count": len(notes),
        "pitch_min": min(note.pitch for note in notes),
        "pitch_max": max(note.pitch for note in notes),
        "median_duration_seconds": round(float(np.median(durations)), 4),
        "shorter_than_80ms_ratio": round(float(np.mean(durations < 0.08)), 4),
        "velocity_p10": round(float(np.percentile(velocities, 10)), 1),
        "velocity_p90": round(float(np.percentile(velocities, 90)), 1),
    }


def _json_default(value: object) -> object:
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vocals", type=Path, required=True)
    parser.add_argument("--instrumental", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()

    for path in (args.vocals, args.instrumental):
        if not path.is_file():
            raise FileNotFoundError(path)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    import torch
    from dettato import Dettato

    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is not available.")
    engine = Dettato.from_pretrained(args.device)
    combined = pretty_midi.PrettyMIDI(initial_tempo=120.0)
    summary: dict[str, object] = {
        "engine": "Dettato 2.0.1",
        "device": args.device,
        "stem_runs": {},
        "reference_midi_used": False,
        "note": (
            "This experiment transcribes separated stems independently and retains "
            "stem provenance. It is not yet the final pianist arrangement."
        ),
    }

    for stem_name, source in (
        ("vocals", args.vocals),
        ("instrumental", args.instrumental),
    ):
        started = time.perf_counter()
        result = engine.transcribe(str(source))
        elapsed = time.perf_counter() - started
        midi = result.to_midi()
        note_count = sum(len(track.notes) for track in midi.instruments)

        # Prefix names so a same-named GM part from two input stems never loses
        # its source identity when the MIDI files are combined.
        for track in midi.instruments:
            track.name = f"{stem_name.upper()} :: {track.name}"
        stem_midi = args.output_dir / f"Du_Thien_Te_{stem_name.title()}.mid"
        midi.write(str(stem_midi))
        combined.instruments.extend(midi.instruments)

        summary["stem_runs"][stem_name] = {
            "input": source.name,
            "elapsed_seconds": round(elapsed, 2),
            "audio_seconds": round(float(result.seconds), 3),
            "reported_counts": result.info,
            "note_count": note_count,
            "tracks": [_track_metrics(track) for track in midi.instruments],
            "midi": str(stem_midi),
        }

        # Drop per-run result tensors before the next source pass.
        del midi, result
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    combined_path = args.output_dir / "Du_Thien_Te_SourceAware_Combined.mid"
    combined.write(str(combined_path))
    summary["combined"] = {
        "midi": str(combined_path),
        "track_count": len(combined.instruments),
        "note_count": sum(len(track.notes) for track in combined.instruments),
        "tracks": [_track_metrics(track) for track in combined.instruments],
    }
    report_path = args.output_dir / "dettato_stem_transcription_report.json"
    report_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=True, indent=2, default=_json_default))


if __name__ == "__main__":
    main()
