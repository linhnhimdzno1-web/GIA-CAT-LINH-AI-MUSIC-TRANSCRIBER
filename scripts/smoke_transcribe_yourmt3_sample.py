"""Run a real-audio transcription experiment and report structural MIDI diagnostics.

The report validates output structure and exposes suspicious note behavior.
It does not measure transcription accuracy because no aligned reference MIDI
exists for this recording.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import librosa
import numpy as np
import pretty_midi

from gcl_transcriber.diagnostics import summarize_midi_structure
from gcl_transcriber.source_coverage import summarize_source_activity_coverage
from gcl_transcriber.transcription import transcribe_audio


def _json_default(value: object) -> object:
    """Convert NumPy scalar values emitted by model adapters to JSON types."""
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


SAMPLE_NAME = (
    "[Vietsub + Pinyin] Dữ thiên tề - 与天齐 - "
    "Chỉ Tiêm Tiếu - 指尖笑.mp3"
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/sample-transcription/Du_Thien_Te_YourMT3.mid"),
    )
    parser.add_argument(
        "--backend",
        choices=("yourmt3", "auto", "ensemble"),
        default="yourmt3",
    )
    args = parser.parse_args()

    repository = Path(__file__).resolve().parents[1]
    source = repository / SAMPLE_NAME
    if not source.is_file():
        raise FileNotFoundError(f"Committed real-audio sample is missing: {source}")

    source_size = source.stat().st_size
    args.output = args.output.resolve()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    result = transcribe_audio(
        source,
        args.output,
        level="balanced",
        # Keep the piano two-handed: source-derived lead/bass plus restrained,
        # confidence-gated chord analysis folded into the existing left-hand track.
        use_chords=True,
        backend=args.backend,
    )
    elapsed_seconds = time.perf_counter() - started

    midi = pretty_midi.PrettyMIDI(str(args.output))
    notes = [note for track in midi.instruments for note in track.notes]
    if not notes:
        raise RuntimeError(f"{result.backend} produced a MIDI with no note events.")
    invalid = [
        note for note in notes
        if not 0 <= note.pitch <= 127
        or not 1 <= note.velocity <= 127
        or note.start < 0
        or note.end <= note.start
        or note.end > result.duration_seconds + 2.0
    ]
    if invalid:
        raise RuntimeError(
            f"{result.backend} output contains {len(invalid)} invalid notes."
        )
    if source.stat().st_size != source_size:
        raise RuntimeError("The source MP3 was modified during transcription.")

    structure, diagnostic_warnings = summarize_midi_structure(
        midi, result.duration_seconds
    )
    source_audio, source_sample_rate = librosa.load(
        str(source), sr=22050, mono=True
    )
    source_coverage = summarize_source_activity_coverage(
        source_audio, source_sample_rate, midi
    )
    summary = {
        "sample": source.name,
        "backend_requested": args.backend,
        "backend": result.backend,
        "duration_seconds": round(result.duration_seconds, 3),
        "transcription_elapsed_seconds": round(elapsed_seconds, 2),
        "tempo_bpm": round(result.tempo_bpm, 2),
        "detected_notes": result.detected_notes,
        "pre_serialization_note_events": result.pre_serialization_notes,
        "exported_notes": result.exported_notes,
        "midi_note_events": len(notes),
        "notes_per_audio_second": round(
            len(notes) / max(result.duration_seconds, 1e-6), 3
        ),
        **structure,
        "source_activity_coverage": source_coverage,
        "midi_bytes": args.output.stat().st_size,
        "reference_midi_used": False,
        "warnings": list(result.warnings) + diagnostic_warnings,
        "diagnostic_note": (
            "Density, register and dynamics warnings are heuristics; "
            "they do not establish transcription accuracy."
        ),
    }
    args.output.with_suffix(".json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=_json_default),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=True, indent=2, default=_json_default))


if __name__ == "__main__":
    main()
