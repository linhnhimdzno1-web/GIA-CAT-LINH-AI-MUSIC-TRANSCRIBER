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



def test_rhythm_report_exposes_half_and_double_time_hypotheses(monkeypatch):
    import gcl_transcriber.rhythm as rhythm_module

    class FakeOnset:
        @staticmethod
        def onset_strength(**kwargs):
            return np.tile(np.asarray([0.0, 1.0, 0.2, 0.1]), 80)

    class FakeBeat:
        @staticmethod
        def beat_track(**kwargs):
            beats = np.arange(0.0, 12.0, 0.6)
            return np.asarray([100.0]), beats

    class FakeLibrosa:
        onset = FakeOnset()
        beat = FakeBeat()

    monkeypatch.setattr(rhythm_module.librosa, "onset", FakeOnset())
    monkeypatch.setattr(rhythm_module.librosa, "beat", FakeBeat())
    report = rhythm_module.analyze_rhythm(np.ones(22050 * 12, dtype=np.float32), 22050)
    assert report.tempo_bpm is not None
    assert report.tempo_hypotheses
    assert any(abs(value - report.tempo_bpm * 0.5) < 0.2 for value in report.tempo_hypotheses)
    assert any(abs(value - report.tempo_bpm * 2.0) < 0.2 for value in report.tempo_hypotheses)
