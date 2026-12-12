from gcl_transcriber.remake_cli import build_parser


def test_remake_cli_defaults_to_source_faithful_cover():
    args = build_parser().parse_args(["original.mp3", "candidate.wav"])
    assert args.seed == 20261210
    assert args.cover_strength == 1.0
    assert "Preserve the original lead vocal melody" in args.prompt
    assert args.api_url == "http://127.0.0.1:8001"


def test_remake_cli_accepts_musical_metadata():
    args = build_parser().parse_args([
        "original.mp3",
        "candidate.wav",
        "--bpm", "123",
        "--key", "A minor",
        "--duration", "137.5",
        "--seed", "42",
    ])
    assert args.bpm == 123
    assert args.key_scale == "A minor"
    assert args.duration == 137.5
    assert args.seed == 42
