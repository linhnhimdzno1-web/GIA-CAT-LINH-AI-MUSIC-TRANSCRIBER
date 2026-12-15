import pretty_midi
import pytest

from gcl_transcriber.diagnostics import summarize_midi_structure


def _note(pitch, start, end, velocity=80):
    return pretty_midi.Note(
        pitch=pitch, start=start, end=end, velocity=velocity
    )


def test_midi_diagnostics_report_register_timing_velocity_and_polyphony():
    midi = pretty_midi.PrettyMIDI()
    right = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    right.notes.extend([
        _note(60, 0.00, 0.05, 120),
        _note(64, 0.02, 0.20, 120),
        _note(60, 0.16, 0.30, 120),
    ])
    left = pretty_midi.Instrument(
        program=0, name="Piano - Left Hand / Accompaniment"
    )
    left.notes.append(_note(61, 0.5, 1.0, 70))
    midi.instruments.extend([right, left])

    summary, warnings = summarize_midi_structure(midi, audio_duration=2.0)

    assert summary["midi_tracks"] == 2
    right_summary = summary["track_summaries"][0]
    assert right_summary["note_count"] == 3
    assert right_summary["pitch_min"] == 60
    assert right_summary["pitch_max"] == 64
    assert right_summary["peak_polyphony"] == 2
    assert right_summary["same_pitch_retriggers_within_120ms"] == 1
    assert right_summary["velocity"]["median"] == 120
    assert any("velocity" in warning for warning in warnings)
    assert any("tay trái" in warning for warning in warnings)


def test_midi_diagnostics_do_not_warn_for_sparse_balanced_notes():
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    track.notes.extend([
        _note(64, 0.0, 0.3, 72),
        _note(67, 0.5, 0.9, 76),
    ])
    midi.instruments.append(track)

    summary, warnings = summarize_midi_structure(midi, audio_duration=4.0)

    assert summary["track_summaries"][0]["peak_polyphony"] == 1
    assert warnings == []


def test_midi_diagnostics_reject_empty_midi_and_invalid_duration():
    midi = pretty_midi.PrettyMIDI()
    with pytest.raises(ValueError, match="no note events"):
        summarize_midi_structure(midi, audio_duration=10.0)
    with pytest.raises(ValueError, match="positive"):
        summarize_midi_structure(midi, audio_duration=0.0)



def test_midi_diagnostics_explain_fast_same_pitch_retriggers():
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    track.notes.extend([
        _note(60, 0.0, 0.2),
        _note(60, 0.2, 0.4),
        _note(60, 0.45, 0.6),
        _note(64, 0.0, 0.3),
    ])
    midi.instruments.append(track)

    summary, _ = summarize_midi_structure(midi, audio_duration=1.0)
    metrics = summary["track_summaries"][0]["same_pitch_retrigger_gap_seconds"]

    assert summary["track_summaries"][0]["same_pitch_retriggers_within_120ms"] == 2
    assert metrics["near_zero_gap_count"] == 1
    assert metrics["median"] == pytest.approx(0.025)
    assert metrics["p90"] == pytest.approx(0.045)
