"""Run the UVR ONNX De-Echo + De-Reverb pass on an isolated vocal stem."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gcl_transcriber.vocal_cleanup import separate_echo_from_vocal_file


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Keep the foreground vocal and separate echo/reverb into a residual."
    )
    parser.add_argument("--input", type=Path, required=True, help="Isolated vocals.wav")
    parser.add_argument("--no-echo-output", type=Path, required=True)
    parser.add_argument("--residual-output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True, help="Verified UVR ONNX graph")
    parser.add_argument("--aggression", type=float, default=5.0)
    args = parser.parse_args()

    report = separate_echo_from_vocal_file(
        input_path=args.input,
        no_echo_output=args.no_echo_output,
        echo_residual_output=args.residual_output,
        report_path=args.report,
        model_path=args.model,
        aggression=args.aggression,
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
