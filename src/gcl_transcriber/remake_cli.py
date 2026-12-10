"""Command-line entry point for the experimental ACE-Step remake route."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from .remake_provider import ACECoverRequest, ACEStepCoverProvider


_FAITHFUL_PROMPT = (
    "Faithful source-conditioned cover of the uploaded song. Preserve the original "
    "lead vocal melody, note intervals, phrase timing, lyrics and language, key, tempo, "
    "chord progression, bass movement, section order and total structure. Do not invent "
    "new melodic phrases, vocal runs, ad-libs, backing vocals or extra sections. Keep "
    "the lead vocal clearly in front with restrained ambience and minimal reverb."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Create an experimental ACE-Step source-conditioned cover. "
            "The result is a candidate and must pass musical identity checks."
        )
    )
    parser.add_argument("source", type=Path, help="Original MP3/WAV file (never modified)")
    parser.add_argument("output", type=Path, help="New WAV output path")
    parser.add_argument("--api-url", default=os.getenv("ACESTEP_API_URL", "http://127.0.0.1:8001"))
    parser.add_argument("--prompt", default=_FAITHFUL_PROMPT)
    parser.add_argument("--bpm", type=int)
    parser.add_argument("--key", dest="key_scale", default="")
    parser.add_argument("--time-signature", default="")
    parser.add_argument("--duration", type=float)
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--cover-strength", type=float, default=1.0)
    parser.add_argument("--timeout", type=float, default=7200.0)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = ACECoverRequest(
        prompt=args.prompt,
        bpm=args.bpm,
        key_scale=args.key_scale,
        time_signature=args.time_signature,
        duration_seconds=args.duration,
        seed=args.seed,
        cover_strength=args.cover_strength,
    )
    provider = ACEStepCoverProvider(
        base_url=args.api_url,
        task_timeout=args.timeout,
    )
    result = provider.create_cover(args.source, args.output, settings)
    print(f"Remake candidate: {result.output_path}")
    print(f"Provenance manifest: {result.manifest_path}")
    print(f"ACE-Step model: {result.model}; seed: {result.seed}")
    print("WARNING: validate melody, timing and structure before MIDI transcription.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
