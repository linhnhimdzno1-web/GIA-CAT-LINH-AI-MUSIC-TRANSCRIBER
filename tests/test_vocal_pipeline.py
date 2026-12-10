from dataclasses import dataclass
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from gcl_transcriber import vocal_pipeline


def test_pipeline_connects_demucs_stem_to_music_fingerprint(monkeypatch, tmp_path):
    source = tmp_path / "song.wav"
    source.write_bytes(b"source")
    vocals = tmp_path / "vocals.wav"
    vocals.write_bytes(b"stem")
    separation = SimpleNamespace(
        source_path=source,
        vocals_path=vocals,
        accompaniment_path=tmp_path / "no_vocals.wav",
        manifest_path=tmp_path / "separation.json",
        model="htdemucs",
        device_used="cpu",
        retried_on_cpu=False,
    )
    calls = []

    class FakeSeparator:
        def separate(self, source_path, output_dir):
            calls.append((source_path, output_dir))
            return separation

    expected = SimpleNamespace(duration_seconds=42.0, tempo_bpm=120.0)
    monkeypatch.setattr(
        vocal_pipeline,
        "build_music_fingerprint_from_vocal_stem",
        lambda mix, stem: expected if mix == source and stem == vocals else None,
    )
    result = vocal_pipeline.analyze_with_vocal_separation(
        source, tmp_path / "workspace", separator=FakeSeparator()
    )

    assert result.separation is separation
    assert result.fingerprint is expected
    assert calls == [(source.resolve(), (tmp_path / "workspace" / "separation").resolve())]


def test_result_to_dict_serializes_paths():
    separation = SimpleNamespace(
        source_path=Path("song.wav"),
        vocals_path=Path("vocals.wav"),
        accompaniment_path=Path("accompaniment.wav"),
        manifest_path=Path("manifest.json"),
        model="htdemucs",
        device_used="cpu",
        retried_on_cpu=True,
    )
    @dataclass(frozen=True)
    class Fingerprint:
        duration_seconds: float
        tempo_bpm: float

    fingerprint = Fingerprint(duration_seconds=30.0, tempo_bpm=100.0)
    result = vocal_pipeline.VocalAnalysisResult(separation, fingerprint)
    payload = vocal_pipeline.result_to_dict(result)
    assert payload["separation"]["source_path"] == "song.wav"
    assert payload["fingerprint"]["tempo_bpm"] == 100.0
