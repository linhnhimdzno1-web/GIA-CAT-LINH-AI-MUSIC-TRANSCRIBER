"""Run a dry-lead-vocal de-reverb pass on an isolated vocal stem."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gcl_transcriber.vocal_cleanup import separate_dry_vocal_file


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Separate the dry lead-vocal component from echo/reverb."
    )
    parser.add_argument("--input", type=Path, required=True, help="Isolated vocals.wav")
    parser.add_argument("--dry-output", type=Path, required=True)
    parser.add_argument("--residual-output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, default=Path("models/audio-separator"))
    args = parser.parse_args()

    report = separate_dry_vocal_file(
        input_path=args.input,
        dry_output=args.dry_output,
        residual_output=args.residual_output,
        report_path=args.report,
        model_directory=args.model_dir,
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
