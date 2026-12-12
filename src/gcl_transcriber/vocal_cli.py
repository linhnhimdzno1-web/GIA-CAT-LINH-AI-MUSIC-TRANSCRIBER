"""CLI for the real vocal-separation and musical-analysis pipeline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .vocal_pipeline import analyze_with_vocal_separation, result_to_dict


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Separate lead vocals and analyze melody/key/tempo/structure."
    )
    parser.add_argument("audio", type=Path, help="Input MP3/WAV file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("gcl-analysis"),
        help="Workspace for separated stems and analysis report",
    )
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--model", default="htdemucs")
    parser.add_argument("--segment-seconds", type=int, default=6)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    from .vocal_separation import DemucsVocalSeparator

    separator = DemucsVocalSeparator(
        model=args.model,
        device=args.device,
        segment_seconds=args.segment_seconds,
    )
    result = analyze_with_vocal_separation(
        args.audio, args.output_dir, separator=separator
    )
    report = result_to_dict(result)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.output_dir / "analysis-report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"report": str(report_path), **report}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
