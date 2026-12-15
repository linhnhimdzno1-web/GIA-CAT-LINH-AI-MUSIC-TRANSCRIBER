from gcl_transcriber.adaptive_remake import generate_ranked_remakes
from gcl_transcriber.remake import MusicFingerprint
from gcl_transcriber.remake_provider import ACECoverRequest


class FakeProvider:
    def __init__(self):
        self.calls = []

    def create_cover(self, source, output, settings):
        self.calls.append((source, output, settings))
        output.write_bytes(b"candidate")


def fingerprint(**overrides):
    values = {
        "duration_seconds": 120.0,
        "tempo_bpm": 120.0,
        "key_pc": 2,
        "chroma_profile": (1.0, 0.1, 0.8, 0.1, 0.2, 0.7, 0.1, 0.5, 0.1, 0.3, 0.1, 0.4),
        "section_boundaries": (25.0, 60.0, 92.0),
        "lead_vocal_activity": 0.8,
        "lead_melody_intervals": (2, -1, 3, -2, 1, 4),
    }
    values.update(overrides)
    return MusicFingerprint(**values)


def test_adaptive_sweep_uses_same_seed_and_selects_best_accepted(tmp_path):
    source = tmp_path / "song.mp3"
    source.write_bytes(b"original")
    provider = FakeProvider()

    def analyze(path):
        if ".s0_90." in path.name:
            return fingerprint(lead_melody_intervals=(2, -1, 3, -2, 1, 4))
        if ".s0_80." in path.name:
            return fingerprint(lead_melody_intervals=(2, 2, 2, 2, 2, 2))
        return fingerprint(lead_melody_intervals=(2, -1, 3, -2, 2, 4))

    result = generate_ranked_remakes(
        source,
        tmp_path / "candidates",
        ACECoverRequest(prompt="faithful piano cover", seed=91),
        fingerprint(),
        analyze,
        provider=provider,
        cover_strengths=(1.0, 0.9, 0.8),
    )

    assert len(result.evaluations) == 3
    assert result.selected_path is not None
    assert ".s0_90." in result.selected_path
    assert all(call[2].seed == 91 for call in provider.calls)
    assert source.read_bytes() == b"original"


def test_adaptive_sweep_does_not_select_when_every_candidate_fails(tmp_path):
    source = tmp_path / "song.mp3"
    source.write_bytes(b"original")
    result = generate_ranked_remakes(
        source,
        tmp_path / "candidates",
        ACECoverRequest(prompt="faithful piano cover"),
        fingerprint(),
        lambda _path: fingerprint(lead_melody_intervals=(0, 0, 0, 0, 0, 0)),
        provider=FakeProvider(),
        cover_strengths=(1.0,),
    )
    assert result.selected_path is None
    assert not result.evaluations[0].accepted


def test_adaptive_sweep_validates_strengths(tmp_path):
    source = tmp_path / "song.mp3"
    source.write_bytes(b"original")
    try:
        generate_ranked_remakes(
            source,
            tmp_path / "candidates",
            ACECoverRequest(prompt="faithful piano cover"),
            fingerprint(),
            lambda _path: fingerprint(),
            provider=FakeProvider(),
            cover_strengths=(1.0, 1.0),
        )
    except ValueError as exc:
        assert "unique" in str(exc)
    else:
        raise AssertionError("duplicate strengths should be rejected")
