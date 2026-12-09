"""Build a conservative pianist MIDI from the source-aware Dettato result."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pretty_midi

from gcl_transcriber.pianist_arrangement import (
    arrange_source_aware_midi,
    estimate_audio_tempo,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--input-midi", type=Path, required=True)
    parser.add_argument("--output-midi", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    for path in (args.audio, args.input_midi):
        if not path.is_file():
            raise FileNotFoundError(path)
    tempo, tempo_source = estimate_audio_tempo(str(args.audio))
    source = pretty_midi.PrettyMIDI(str(args.input_midi))
    arranged, report = arrange_source_aware_midi(
        source, tempo_bpm=tempo, tempo_source=tempo_source
    )
    args.output_midi.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    arranged.write(str(args.output_midi))
    payload = asdict(report)
    payload.update({
        "input_midi": str(args.input_midi),
        "output_midi": str(args.output_midi),
        "policy": {
            "vocal_stem_is_primary_melody": True,
            "instrumental_bass_is_left_hand": True,
            "piano_epiano_guitar_synth_are_piano_accompaniment": True,
            "drum_tracks_ignored": True,
            "inferred_notes_added": False,
            "source_velocity_preserved": True,
            "tempo_estimated_from_audio_not_midi_default": True,
        },
        "note": (
            "Conservative first pianist reduction. Source notes and timing are "
            "preserved; no unsupported chord tones are invented. Review by listening "
            "before treating this as a final piano performance."
        ),
    })
    args.report.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
