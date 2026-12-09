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


def test_midi_diagnostics_flag_fragmented_notes_retriggers_and_flat_dynamics():
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    track.notes.extend([
        _note(60, 0.00, 0.045, 98),
        _note(60, 0.060, 0.105, 98),
        _note(60, 0.120, 0.165, 98),
        _note(60, 0.180, 0.225, 98),
        _note(62, 0.25, 0.295, 98),
        _note(64, 0.35, 0.395, 98),
        _note(65, 0.45, 0.495, 98),
        _note(67, 0.55, 0.595, 98),
        _note(69, 0.65, 0.695, 98),
        _note(71, 0.75, 0.795, 98),
        _note(72, 0.85, 0.895, 98),
        _note(74, 0.95, 0.995, 98),
    ])
    midi.instruments.append(track)

    summary, warnings = summarize_midi_structure(midi, audio_duration=2.0)

    metrics = summary["track_summaries"][0]
    assert metrics["same_pitch_retrigger_ratio"] > 0
    assert metrics["velocity_spread_p90_p10"] == 0
    assert any("ngắn hơn 80 ms" in warning for warning in warnings)
    assert any("đánh lại cùng cao độ" in warning for warning in warnings)
    assert any("dynamics gần như phẳng" in warning for warning in warnings)


def test_midi_diagnostics_report_a_bounded_quality_score():
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    track.notes.extend([
        _note(64, 0.0, 0.3, 70),
        _note(67, 0.5, 0.9, 78),
        _note(69, 1.0, 1.4, 74),
    ])
    midi.instruments.append(track)

    summary, _warnings = summarize_midi_structure(midi, audio_duration=2.0)

    assert "quality_score" in summary
    assert 0 <= summary["quality_score"] <= 100
