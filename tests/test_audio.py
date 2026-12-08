import numpy as np
import soundfile as sf

from gcl_transcriber.audio import load_audio, summarize_audio


def test_load_and_summarize_wav(tmp_path):
    source = tmp_path / "tone.wav"
    rate = 22050
    sf.write(source, np.zeros(rate, dtype=np.float32), rate)
    summary = summarize_audio(load_audio(source))
    assert summary.sample_rate == rate
    assert summary.duration_seconds == 1.0
    assert summary.peak_amplitude == 0.0
