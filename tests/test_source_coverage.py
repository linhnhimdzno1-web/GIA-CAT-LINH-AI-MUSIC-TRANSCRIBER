import numpy as np
import pretty_midi

from gcl_transcriber.source_coverage import summarize_source_activity_coverage


def test_source_activity_coverage_flags_active_audio_without_midi_notes():
    sample_rate = 1000
    time = np.arange(5000, dtype=np.float32) / sample_rate
    audio = 0.2 * np.sin(2 * np.pi * 220 * time)
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano")
    track.notes.append(pretty_midi.Note(72, 80, 0.0, 1.0))
    midi.instruments.append(track)

    report = summarize_source_activity_coverage(audio, sample_rate, midi)

    assert report["active_source_windows"] > 0
    assert report["uncovered_source_windows"] > 0
    assert report["coverage_ratio"] < 1.0
    assert report["method"] == "sliding_rms_activity_vs_any_midi_note"
    assert "does not prove melody/phrase accuracy" in report["interpretation"]


def test_source_activity_coverage_handles_complete_note_activity():
    sample_rate = 1000
    time = np.arange(3000, dtype=np.float32) / sample_rate
    audio = 0.2 * np.sin(2 * np.pi * 220 * time)
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano")
    track.notes.append(pretty_midi.Note(72, 80, 0.0, 3.0))
    midi.instruments.append(track)

    report = summarize_source_activity_coverage(audio, sample_rate, midi)

    assert report["uncovered_source_windows"] == 0
    assert report["coverage_ratio"] == 1.0


def test_source_activity_coverage_rejects_invalid_audio():
    midi = pretty_midi.PrettyMIDI()
    try:
        summarize_source_activity_coverage(np.zeros(10), 0, midi)
    except ValueError as error:
        assert "sample_rate" in str(error)
    else:
        raise AssertionError("invalid sample rate must be rejected")
