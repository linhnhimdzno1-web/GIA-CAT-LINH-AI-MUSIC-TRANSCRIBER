"""Command-line entry point for audio inspection."""

import argparse
import json

from .audio import load_audio, summarize_audio


def main() -> None:
    parser = argparse.ArgumentParser(prog="gcl-transcriber")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Inspect an audio file")
    inspect.add_argument("audio_path")
    inspect.add_argument("--sample-rate", type=int, default=22050)
    args = parser.parse_args()
    if args.command == "inspect":
        summary = summarize_audio(load_audio(args.audio_path, args.sample_rate))
        print(json.dumps(summary.__dict__, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
