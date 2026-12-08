import numpy as np
import soundfile as sf

from gcl_transcriber.transcription import transcribe_audio


def test_transcribe_sine_audio_to_verified_midi(tmp_path):
    sr = 22050
    time = np.arange(sr * 2) / sr
    audio = 0.3 * np.sin(2 * np.pi * 440 * time)
    source = tmp_path / "tone.wav"
    destination = tmp_path / "result.mid"
    sf.write(source, audio, sr)

    result = transcribe_audio(source, destination, use_chords=False)

    assert destination.is_file()
    assert result.duration_seconds > 1.9
    assert result.tempo_bpm >= 40
    assert result.detected_notes >= 1
    assert result.exported_notes >= 1
