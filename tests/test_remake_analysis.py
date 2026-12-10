from dataclasses import dataclass

import numpy as np
import pytest

from gcl_transcriber import remake_analysis


@dataclass(frozen=True)
class Note:
    start: float
    end: float
    pitch: int


def test_build_fingerprint_uses_audio_and_lead_analysis(monkeypatch):
    monkeypatch.setattr(
        remake_analysis.librosa.feature,
        "chroma_stft",
        lambda **_kwargs: np.tile(np.arange(1, 13, dtype=np.float32)[:, None], (1, 8)),
    )
    monkeypatch.setattr(
        remake_analysis.librosa.beat,
        "tempo",
        lambda **_kwargs: np.asarray([123.0, 124.0, 122.0]),
    )
    monkeypatch.setattr(
        remake_analysis,
        "analyze_sections",
        lambda *_args: type("Sections", (), {"candidate_boundaries": (5.0, 12.0)})(),
    )
    monkeypatch.setattr(
        remake_analysis,
        "analyze_phrases",
        lambda _notes: type(
            "Phrases",
            (),
            {"phrases": (type("Phrase", (), {"intervals": (2, -1, 3)})(),)},
        )(),
    )

    result = remake_analysis.build_music_fingerprint(
        np.ones(16000 * 20, dtype=np.float32),
        16000,
        [Note(0.0, 1.0, 60), Note(0.8, 1.8, 62), Note(3.0, 4.0, 61)],
    )

    assert result.duration_seconds == 20.0
    assert result.tempo_bpm == 123.0
    assert result.section_boundaries == (5.0, 12.0)
    assert result.lead_melody_intervals == (2, -1, 3)
    assert result.lead_vocal_activity == pytest.approx(0.14)


def test_key_estimator_does_not_confuse_mode_ambiguity_with_tonic_ambiguity():
    profile = remake_analysis._MAJOR_PROFILE
    assert remake_analysis._key_pitch_class(profile) == 0


def test_build_fingerprint_rejects_invalid_audio():
    with pytest.raises(ValueError, match="finite samples"):
        remake_analysis.build_music_fingerprint(
            np.asarray([0.0, np.nan], dtype=np.float32),
            22050,
            [],
        )


def test_build_fingerprint_requires_positive_sample_rate():
    with pytest.raises(ValueError, match="sample_rate"):
        remake_analysis.build_music_fingerprint(
            np.ones(100, dtype=np.float32),
            0,
            [],
        )
