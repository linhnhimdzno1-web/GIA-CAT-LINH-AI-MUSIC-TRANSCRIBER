from types import SimpleNamespace

import numpy as np
import pytest

from gcl_transcriber.music_theory import (
    analyze_chords,
    analyze_music_theory,
    estimate_key,
)


def _chroma_for_chord(root: int, quality: str, frames: int = 90) -> np.ndarray:
    intervals = {
        "major": (0, 4, 7),
        "minor": (0, 3, 7),
        "diminished": (0, 3, 6),
        "dominant7": (0, 4, 7, 10),
    }[quality]
    chroma = np.zeros((12, frames), dtype=np.float32)
    for interval in intervals:
        chroma[(root + interval) % 12, :] = 1.0
    return chroma


def test_estimate_key_ranks_a_clear_c_major_profile():
    profile = np.asarray(
        [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
        dtype=np.float32,
    )
    candidates = estimate_key(np.repeat(profile[:, None], 40, axis=1))
    assert candidates
    assert candidates[0].name == "C major"
    assert candidates[0].score > candidates[-1].score


def test_estimate_key_returns_no_guess_for_silence():
    assert estimate_key(np.zeros((12, 20), dtype=np.float32)) == ()


def test_chord_analysis_exposes_alternatives_and_omits_ambiguous_frames():
    chroma = _chroma_for_chord(9, "minor")
    segments = analyze_chords(chroma, sample_rate=22050, hop_length=512)
    assert segments
    assert segments[0].chord == "Am"
    assert segments[0].confidence >= 0.58
    assert segments[0].alternatives

    ambiguous = np.ones((12, 90), dtype=np.float32)
    assert analyze_chords(ambiguous, sample_rate=22050, hop_length=512) == ()


def test_music_theory_analysis_returns_unknown_for_silence():
    report = analyze_music_theory(np.zeros(22050, dtype=np.float32), 22050)
    assert report.key is None
    assert report.chords == ()
    assert report.warnings


def test_music_theory_rejects_invalid_audio_shape():
    with pytest.raises(ValueError, match="mono"):
        analyze_music_theory(np.zeros((2, 22050), dtype=np.float32), 22050)



def test_chord_analysis_uses_low_register_bass_for_inversion():
    chroma = _chroma_for_chord(9, "minor")
    bass = SimpleNamespace(
        pitch=48, start=0.0, end=2.0, confidence=0.95
    )
    segments = analyze_chords(
        chroma, sample_rate=22050, hop_length=512, note_evidence=[bass]
    )
    assert segments
    assert segments[0].chord == "Am"
    assert segments[0].bass_pitch_class == 0
    assert segments[0].inversion == "first"
