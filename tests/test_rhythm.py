import numpy as np
import pytest

from gcl_transcriber.rhythm import analyze_rhythm, rank_meter_hypotheses


def test_meter_ranker_prefers_repeated_four_beat_downbeat_pattern():
    accents = np.tile(np.asarray([10.0, 1.0, 1.0, 1.0]), 8)
    ranked = rank_meter_hypotheses(accents)
    assert ranked
    assert ranked[0].label == "4/4"


def test_meter_ranker_returns_unknown_for_flat_accent_profile():
    assert rank_meter_hypotheses(np.ones(32, dtype=np.float32)) == ()


def test_rhythm_analysis_returns_unknown_for_short_or_silent_audio():
    short = analyze_rhythm(np.zeros(22050, dtype=np.float32), 22050)
    silent = analyze_rhythm(np.zeros(22050 * 6, dtype=np.float32), 22050)
    assert short.tempo_bpm is None
    assert short.meter is None
    assert silent.tempo_bpm is None
    assert silent.meter is None


def test_rhythm_analysis_rejects_non_mono_audio():
    with pytest.raises(ValueError, match="mono"):
        analyze_rhythm(np.zeros((2, 22050 * 6), dtype=np.float32), 22050)
