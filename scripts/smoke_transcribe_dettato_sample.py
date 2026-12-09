"""Run Dettato as an independent challenger on the committed real-audio sample.

This is an evaluation path, not yet the production transcription backend.
It writes a MIDI and a structural report so it can be A/B compared with V1.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pretty_midi

from gcl_transcriber.diagnostics import summarize_midi_structure

SAMPLE_NAME = (
    "[Vietsub + Pinyin] Dữ thiên tề - 与天齐 - "
    "Chỉ Tiêm Tiếu - 指尖笑.mp3"
)


def _json_default(value: object) -> object:
    """Convert NumPy scalar/array diagnostics to standard JSON values."""
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(
        "artifacts/dettato-challenger/Du_Thien_Te_Dettato.mid"
    ))
    parser.add_argument(
        "--device", choices=("auto", "cpu", "cuda"), default="cpu",
        help="Use CPU in CI for deterministic memory budgeting; use cuda for local GPU trials.",
    )
    args = parser.parse_args()

    repository = Path(__file__).resolve().parents[1]
    source = repository / SAMPLE_NAME
    if not source.is_file():
        raise FileNotFoundError(f"Committed sample is missing: {source}")

    import dettato

    device = args.device
    if device == "auto":
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"

    args.output = args.output.resolve()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    engine = dettato.Dettato.from_pretrained(device)
    result = engine.transcribe(str(source))
    result.save_midi(str(args.output))
    elapsed = time.perf_counter() - started

    midi = pretty_midi.PrettyMIDI(str(args.output))
    note_count = sum(len(track.notes) for track in midi.instruments)
    if note_count == 0:
        raise RuntimeError("Dettato produced no note events; challenger run is invalid.")

    try:
        import soundfile as sf
        info = sf.info(str(source))
        duration = float(info.duration)
    except Exception:
        import librosa
        duration = float(librosa.get_duration(path=str(source)))

    structure, warnings = summarize_midi_structure(midi, duration)
    tracks = [
        {
            "name": track.name,
            "program": int(track.program),
            "is_drum": bool(track.is_drum),
            "note_count": len(track.notes),
        }
        for track in midi.instruments
    ]
    report = {
        "candidate": "Dettato 2.0.1",
        "sample": source.name,
        "device": device,
        "elapsed_seconds": round(elapsed, 2),
        "audio_duration_seconds": round(duration, 3),
        "midi_note_events": note_count,
        "midi_tracks": len(midi.instruments),
        "tracks": tracks,
        **structure,
        "warnings": warnings,
        "midi_bytes": args.output.stat().st_size,
        "reference_midi_used": False,
        "evaluation_note": (
            "Structural diagnostics are not transcription accuracy or a subjective "
            "listening score. Compare the MIDI by rendering and listening against the source."
        ),
    }
    report_path = args.output.with_suffix(".json")
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=True, indent=2, default=_json_default))


if __name__ == "__main__":
    main()
