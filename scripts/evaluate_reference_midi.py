"""Evaluate a predicted MIDI against a reference MIDI with optional audio alignment."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from gcl_transcriber.reference_eval import (
    estimate_audio_midi_alignment,
    evaluate_midi_notes,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", required=True, help="Original MP3/WAV used for transcription")
    parser.add_argument("--reference", required=True, help="Reference piano MIDI")
    parser.add_argument("--predicted", required=True, help="Ensemble output MIDI")
    parser.add_argument("--offset", type=float, help="Reference lead-in offset on audio timeline")
    parser.add_argument("--scale", type=float, help="Reference time scale relative to audio")
    parser.add_argument("--onset-tolerance", type=float, default=0.10)
    args = parser.parse_args()

    alignment = None
    offset = args.offset
    scale = args.scale
    if offset is None or scale is None:
        alignment = estimate_audio_midi_alignment(args.audio, args.reference)
        if offset is None:
            offset = alignment.offset_seconds
        if scale is None:
            scale = alignment.time_scale

    result = evaluate_midi_notes(
        args.predicted,
        args.reference,
        reference_offset_seconds=offset,
        reference_time_scale=scale,
        onset_tolerance_seconds=args.onset_tolerance,
    )
    report = {
        "alignment": asdict(alignment) if alignment is not None else {
            "offset_seconds": offset,
            "time_scale": scale,
            "source": "manual",
        },
        "evaluation": result.to_dict(),
        "warning": (
            "Global chroma alignment is approximate. Inspect local timing and "
            "reference arrangement before interpreting scores as musical quality."
        ),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
