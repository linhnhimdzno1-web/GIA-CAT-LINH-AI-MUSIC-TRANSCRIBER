"""Run the specialist YourMT3+ full-mix model on the committed real-world sample.

This is a model-quality experiment, separate from the lightweight Windows
portable build. It validates output structure, not note accuracy (there is no
aligned reference MIDI for this recording).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pretty_midi

from gcl_transcriber.transcription import transcribe_audio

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
    args = parser.parse_args()

    repository = Path(__file__).resolve().parents[1]
    source = repository / SAMPLE_NAME
    if not source.is_file():
        raise FileNotFoundError(f"Committed real-audio sample is missing: {source}")

    source_size = source.stat().st_size
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = transcribe_audio(
        source,
        args.output,
        level="balanced",
        use_chords=False,
        backend="yourmt3",
    )

    midi = pretty_midi.PrettyMIDI(str(args.output))
    notes = [note for track in midi.instruments for note in track.notes]
    if not notes:
        raise RuntimeError("YourMT3+ produced a MIDI with no note events.")
    invalid = [
        note for note in notes
        if not 0 <= note.pitch <= 127
        or not 1 <= note.velocity <= 127
        or note.start < 0
        or note.end <= note.start
        or note.end > result.duration_seconds + 2.0
    ]
    if invalid:
        raise RuntimeError(f"YourMT3+ output contains {len(invalid)} invalid notes.")
    if source.stat().st_size != source_size:
        raise RuntimeError("The source MP3 was modified during transcription.")

    summary = {
        "sample": source.name,
        "backend": result.backend,
        "duration_seconds": round(result.duration_seconds, 3),
        "tempo_bpm": round(result.tempo_bpm, 2),
        "detected_notes": result.detected_notes,
        "exported_notes": result.exported_notes,
        "midi_note_events": len(notes),
        "midi_tracks": len(midi.instruments),
        "midi_bytes": args.output.stat().st_size,
        "reference_midi_used": False,
        "warnings": list(result.warnings),
    }
    args.output.with_suffix(".json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
