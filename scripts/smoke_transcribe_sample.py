"""Real-audio smoke test for the committed Dữ Thiên Tề MP3 sample.

This verifies that the packaged project's Basic Pitch path can analyze a real
full-mix recording and produce a structurally valid MIDI without a reference
MIDI. It is a pipeline smoke test, not an objective transcription-accuracy
benchmark.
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
        default=Path("artifacts/sample-transcription/Du_Thien_Te_BasicPitch.mid"),
    )
    args = parser.parse_args()

    repository = Path(__file__).resolve().parents[1]
    source = repository / SAMPLE_NAME
    if not source.is_file():
        raise FileNotFoundError(f"Committed real-audio test sample is missing: {source}")

    source_size = source.stat().st_size
    if source_size < 100_000:
        raise RuntimeError("The real-audio test sample is unexpectedly small.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = transcribe_audio(
        source,
        args.output,
        level="balanced",
        # Keep the smoke-test MIDI faithful to model detections. Inferred
        # chord accompaniment can mask transcription errors and make a weak
        # full-mix baseline sound rhythmically cluttered.
        use_chords=False,
        backend="basic_pitch",
    )

    if not args.output.is_file() or args.output.stat().st_size < 100:
        raise RuntimeError("Transcription did not create a usable MIDI file.")

    midi = pretty_midi.PrettyMIDI(str(args.output))
    notes = [note for instrument in midi.instruments for note in instrument.notes]
    if not notes:
        raise RuntimeError("Real-audio transcription produced a MIDI with no notes.")

    invalid = [
        note for note in notes
        if not 0 <= note.pitch <= 127
        or not 1 <= note.velocity <= 127
        or note.start < 0
        or note.end <= note.start
        or note.end > result.duration_seconds + 2.0
    ]
    if invalid:
        raise RuntimeError(f"MIDI contains {len(invalid)} invalid or out-of-range note events.")

    if source.stat().st_size != source_size:
        raise RuntimeError("The source MP3 was modified during transcription.")

    summary = {
        "sample": source.name,
        "source_bytes": source_size,
        "duration_seconds": round(result.duration_seconds, 3),
        "tempo_bpm": round(result.tempo_bpm, 2),
        "backend": result.backend,
        "detected_notes": result.detected_notes,
        "exported_notes": result.exported_notes,
        "midi_note_events": len(notes),
        "midi_tracks": len(midi.instruments),
        "detected_chords": result.detected_chords,
        "midi_bytes": args.output.stat().st_size,
        "midi_path": str(args.output),
        "reference_midi_used": False,
        "warnings": list(result.warnings),
    }
    report_path = args.output.with_suffix(".json")
    report_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
